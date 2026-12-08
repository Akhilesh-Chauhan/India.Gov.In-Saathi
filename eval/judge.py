"""Claude on Amazon Bedrock as the DeepEval judge (Anthropic SDK Bedrock client), with token accounting."""
import asyncio
import contextvars
import json
import threading
import time

import anthropic
from deepeval.models import DeepEvalBaseLLM

import config

# Which test row / metric a judge call belongs to; set by run_eval before each measure (copied into worker threads).
CURRENT = contextvars.ContextVar("judge_call_tag", default=("-", "-"))

NO_EFFORT = ("haiku-4-5", "sonnet-4-5")  # these models reject output_config.effort


def _passing_fault(e):
    """A failure that waiting can cure: the service is down or overloaded, or the network dropped."""
    return isinstance(e, anthropic.APIConnectionError) or (
        isinstance(e, anthropic.APIStatusError) and (e.status_code >= 500 or e.status_code in (408, 429)))


def access_refused(e):
    """AWS turned the call away because of the access itself, not because the service is busy: the session in eval/.env
    has expired, the key is not accepted or may not call this model (HTTP 401 or 403), or no key was found. Waiting
    cannot cure it; fresh keys in eval/.env do. (6 Dec 2026: a temporary session expired about four hours after it was
    issued, which is less than a full run takes.)"""
    if isinstance(e, anthropic.APIStatusError) and getattr(e, "status_code", None) in (401, 403):
        return True
    return type(e).__name__ in ("NoCredentialsError", "PartialCredentialsError", "CredentialRetrievalError")


def access_note(e):
    """One line for the person at the keyboard: what AWS said (account numbers left out) and what to do."""
    import re
    said = re.sub(r"arn:aws\S*|\b\d{12}\b", "...", " ".join(str(e).split()))[:160] or type(e).__name__
    return (f"AWS refused the judge call ({said}). The access in eval/.env has expired or is not accepted: put a fresh "
            "session there (AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_SESSION_TOKEN).")


def judge_answers(model_id=None, calls=5, need=4):
    """Does the judge model answer right now? Sends `calls` one-word requests at once, without the SDK's retries.
    Returns (True, None) when at least `need` are answered, else (False, the last error). An error that waiting cannot
    cure (rejected credentials, an unknown model) is raised as it is."""
    from concurrent.futures import ThreadPoolExecutor
    client = anthropic.AnthropicBedrock(aws_region=config.AWS_REGION, max_retries=0, timeout=60)

    def one(_):
        try:
            client.messages.create(model=model_id or config.JUDGE_MODEL, max_tokens=10,
                                   messages=[{"role": "user", "content": "Reply with the single word: ok"}])
        except Exception as e:
            if not _passing_fault(e):
                raise
            return e
    with ThreadPoolExecutor(calls) as pool:
        errors = [e for e in pool.map(one, range(calls)) if e is not None]
    return calls - len(errors) >= need, (errors[-1] if errors else None)


def wait_for_judge(model_id=None, limit_min=None, every_s=240, note=print, answers=judge_answers, sleep=time.sleep):
    """Wait until the judge model answers, testing it every `every_s` seconds for at most `limit_min` minutes
    (config.JUDGE_WAIT_MIN; 0 = test once and do not wait). True when it answers, False when the time is up.
    Says nothing when the first test is answered."""
    limit_s = (config.JUDGE_WAIT_MIN if limit_min is None else limit_min) * 60
    waited = 0.0
    while True:
        ok, err = answers(model_id)
        if ok:
            if waited:
                note(f"{time.strftime('%H:%M:%S')} The judge model answers again (after about {waited / 60:.0f} min).")
            return True
        why = f"{type(err).__name__}: {str(err)[:140]}"
        if waited >= limit_s:
            note(f"{time.strftime('%H:%M:%S')} The judge model does not answer ({why})"
                 + (f"; gave up after {waited / 60:.0f} min (JUDGE_WAIT_MIN)." if waited else "."))
            return False
        pause = min(every_s, limit_s - waited)
        note(f"{time.strftime('%H:%M:%S')} The judge model does not answer ({why}). Testing again in {pause / 60:.0f} min; "
             f"waiting at most {limit_s / 60:.0f} min in all (JUDGE_WAIT_MIN).")
        sleep(pause)
        waited += pause


class BedrockClaudeJudge(DeepEvalBaseLLM):
    def __init__(self, model_id=config.JUDGE_MODEL):
        self.model_id = model_id
        self.usage = []  # one dict per API call
        self.live_file = None  # optional path: each call's usage is also appended here as it happens (progress.py)
        self._lock = threading.Lock()
        self._no_native_json = False
        super().__init__(model_id)

    def load_model(self):
        # Bedrock has no server-side refusal fallback; the SDK middleware re-runs a policy decline on the fallback model.
        # betas=[]: Bedrock in.* profiles reject the middleware's default fallback-credit beta header.
        middleware = ([anthropic.BetaRefusalFallbackMiddleware([{"model": config.JUDGE_FALLBACK_MODEL}], betas=[])]
                      if config.JUDGE_FALLBACK_MODEL else None)
        # Credentials come from the standard AWS chain (env vars / eval/.env, ~/.aws profile, role).
        # The Bedrock runtime client: in ap-south-1 Claude is served through inference profiles (in.* / global.*),
        # which the newer Mantle endpoint does not serve there (404 on 16-Oct-2026).
        return anthropic.AnthropicBedrock(aws_region=config.AWS_REGION, middleware=middleware, max_retries=4)

    def _record(self, message, seconds):
        u = message.usage
        hops = getattr(u, "iterations", None) or [u]  # with a fallback, every attempt is billed separately
        rec = {"row": CURRENT.get()[0], "metric": CURRENT.get()[1], "model": getattr(message, "model", self.model_id),
               "input_tokens": sum(getattr(h, "input_tokens", 0) or 0 for h in hops),
               "output_tokens": sum(getattr(h, "output_tokens", 0) or 0 for h in hops),
               "cache_read_tokens": sum(getattr(h, "cache_read_input_tokens", 0) or 0 for h in hops),
               "cache_write_tokens": sum(getattr(h, "cache_creation_input_tokens", 0) or 0 for h in hops),
               "attempts": len(hops), "seconds": round(seconds, 2)}
        with self._lock:
            self.usage.append(rec)
            if self.live_file:
                with open(self.live_file, "a", encoding="utf-8") as f:
                    f.write(json.dumps(rec) + "\n")

    def _create(self, prompt, output_config):
        t0 = time.monotonic()
        kwargs = {"output_config": output_config} if output_config else {}
        message = self.model.beta.messages.create(
            model=self.model_id, max_tokens=16000, messages=[{"role": "user", "content": prompt}], **kwargs)
        self._record(message, time.monotonic() - t0)
        if message.stop_reason == "refusal":
            raise RuntimeError(f"Judge declined to grade: {message.stop_details}")
        return next(b.text for b in message.content if b.type == "text")

    def generate(self, prompt, schema=None):
        # effort = depth of thinking, the main cost lever after the model choice
        base = {} if any(x in self.model_id for x in NO_EFFORT) else {"effort": config.JUDGE_EFFORT}
        if schema is None:
            return self._create(prompt, base)
        json_schema = anthropic.transform_schema(schema)
        if not self._no_native_json:
            try:
                return schema.model_validate_json(self._create(prompt, {**base, "format": {"type": "json_schema", "schema": json_schema}}))
            except anthropic.BadRequestError as e:
                if "format" not in str(e):
                    raise
                self._no_native_json = True  # e.g. in.* India profiles on Bedrock reject output_config.format
        text = self._create(prompt + "\n\nReply with ONLY a JSON object (no prose, no code fence) that matches this JSON "
                            "schema:\n" + json.dumps(json_schema), base)
        return schema.model_validate_json(text[text.find("{"):text.rfind("}") + 1])

    async def a_generate(self, prompt, schema=None):
        return await asyncio.to_thread(self.generate, prompt, schema)

    def get_model_name(self):
        return f"{self.model_id} (Bedrock {config.AWS_REGION})"


if __name__ == "__main__":
    # python judge.py --check : does the judge answer right now? Two one-word calls, nothing is graded.
    # Exit status 0 = it answers, 3 = the service does not answer, 4 = AWS refused the access (expired session).
    import sys
    try:
        ok, err = judge_answers(calls=2, need=1)
    except Exception as e:
        if not access_refused(e):
            raise
        print(access_note(e))
        sys.exit(4)
    if ok:
        print(f"The judge model answers: {config.JUDGE_MODEL} (Bedrock {config.AWS_REGION}).")
        sys.exit(0)
    print(f"The judge model does not answer right now ({type(err).__name__}: {str(err)[:140]}).")
    sys.exit(3)
