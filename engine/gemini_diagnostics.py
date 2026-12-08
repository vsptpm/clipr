"""Bounded, quota-accounted Gemini connectivity and structured-output probes."""
import argparse
import json
import re
import time
from contextlib import closing
from pathlib import Path

from .routing import Deferred, Router, client, digest, load_settings, slot

PROBE_SCHEMA = {"type":"object","properties":{"result":{"type":"string"}},"required":["result"]}


def describe_request(inputs, schema, timeout, output_tokens, reserved):
    return dict(method="interactions.create",modalities=sorted({part["type"] for part in inputs}),
                inputBytes=sum(len(part["text"].encode("utf-8")) for part in inputs if part["type"]=="text"),
                schemaBytes=len(json.dumps(schema,separators=(",",":")).encode()) if schema else 0,
                schemaDigest=digest(schema) if schema else None,timeoutSeconds=timeout,
                outputTokenLimit=output_tokens,store=False,reservedInputTokens=reserved)


def provider_error(exc):
    from .provider_health import ConfigurationError
    if isinstance(exc,ConfigurationError):
        return dict(code=None,type="ConfigurationError",category="configuration")
    code = getattr(exc,"code",None) or getattr(exc,"status_code",None)
    envelope = getattr(exc,"details",None)
    if envelope is None:
        envelope = getattr(exc,"body",None)
    if isinstance(envelope,list) and len(envelope)==1:
        envelope = envelope[0]
    inner = envelope.get("error",envelope) if isinstance(envelope,dict) else {}
    if not isinstance(inner,dict):
        inner = {}
    status = getattr(exc,"status",None) or inner.get("status")
    result = dict(code=code,type=type(exc).__name__,
                  category="provider-http" if isinstance(code,int) else "transport-or-validation")
    headers = getattr(getattr(exc,"response",None),"headers",{})
    media_type = headers.get("content-type","").partition(";")[0].strip().lower()
    if re.fullmatch(r"[a-z0-9.+-]+/[a-z0-9.+-]+",media_type):
        result["responseMediaType"] = media_type
    if isinstance(status,str) and re.fullmatch(r"[A-Z_]+",status):
        result["providerStatus"] = status
    details = inner.get("details")
    if isinstance(details,list):
        reasons = sorted({value["reason"] for value in details if isinstance(value,dict)
                          and isinstance(value.get("reason"),str) and re.fullmatch(r"[A-Z_]{1,80}",value["reason"])})
        if reasons:
            result["providerReasons"] = reasons
    message = inner.get("message") or getattr(exc,"message",None)
    # Error bodies can echo inputs. Only retain recognised provider availability messages.
    if isinstance(message,str):
        for phrase in ("model is currently experiencing high demand","service is currently unavailable",
                       "the model is overloaded","resource has been exhausted","deadline exceeded"):
            if phrase in message.casefold():
                result["providerMessageClass"] = phrase
                break
        result["providerMessageBytes"] = len(message.encode())
    return result


def transient(failure):
    return failure.get("code") in (500,502,503,504) or failure.get("type") in (
        "APITimeoutError","ConnectError","ConnectTimeout","ReadTimeout","TimeoutError")


def probe(router, model, kind):
    from .youtube import counts

    schema = PROBE_SCHEMA if kind=="json" else None
    prompt = "Return a JSON object with result set to OK." if schema else "Reply exactly OK."
    inputs = [{"type":"text","text":prompt}]
    reserved = 512
    report = dict(model=model,probe=kind,requests=0,retryAttempt=0,youtubeSecondsReserved=0,
                  config=describe_request(inputs,schema,30,128,reserved),tokens=counts(None))
    try:
        connection = client()
        try:
            receipt = router.reserve(model,reserved)
        except BaseException:
            connection.close()
            raise
    except Deferred as exc:
        return dict(report,status="deferred",reason=str(exc),retryAt=exc.until)
    report.update(requests=1,status="failed")
    started = time.monotonic()
    try:
        response_format = {"response_format":{"type":"text","mime_type":"application/json","schema":schema}} if schema else {}
        with connection as api:
            result = api.interactions.create(model=model.removeprefix("models/"),input=inputs,store=False,
                timeout=30,generation_config={"max_output_tokens":128},**response_format)
        report["tokens"] = counts(result.usage)
        report["responseStatus"] = result.status
        text = result.output_text or ""
        report["responseBytes"] = len(text.encode())
        report["transportCompleted"] = result.status=="completed"
        valid = (json.loads(text)=={"result":"OK"}) if schema else bool(text.strip())
        report["assertionPassed"] = valid
        if not report["transportCompleted"] or not valid:
            raise ValueError("Probe response did not match the expected value")
        report["status"] = "ok"
    except Exception as exc:
        report["failure"] = provider_error(exc)
        code = report["failure"]["code"]
        router.provider_failed(model,report["failure"])
    finally:
        report["latencySeconds"] = round(time.monotonic()-started,3)
        router.finish(receipt,report["status"],report["tokens"])
        router.record(model,f"interactions-probe-{kind}",report["status"]=="ok",
                      {**report,"code":report.get("failure",{}).get("code"),
                       "transient":transient(report.get("failure",{}))})
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model",required=True)
    parser.add_argument("--probe",choices=("connectivity","json"),required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--confirm-analysis",action="store_true",required=True)
    args = parser.parse_args()
    load_settings()
    with slot("analysis"):
        router = Router()
        with closing(router.db):
            try:
                result = probe(router,args.model,args.probe)
            except ValueError as error:
                result = dict(status="rejected",requests=0,model=args.model,reason=str(error))
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps(result,indent=2))
    return int(result["status"]!="ok")


if __name__ == "__main__":
    raise SystemExit(main())
