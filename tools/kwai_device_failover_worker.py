#!/usr/bin/env python3
"""Fail-closed Kwai Android executor with physical-primary/MEmu-standby routing.

This worker does not claim work. It accepts exactly one already-leased job through
KWAI_* environment variables, so the central queue/ledger remains authoritative.
It may switch from the physical device to MEmu only before an irreversible publish
request and only for executor/device failures.

The irreversible boundary is fenced by two externally configured queue callbacks:
ANTHARES_QUEUE_STARTED_COMMAND_JSON and ANTHARES_QUEUE_COMPLETE_COMMAND_JSON.
Each value must be a JSON argv array. No shell is used. Publication is impossible
unless the STARTED callback succeeds. After a verified publication, the job is
persisted locally as published_pending_ack before COMPLETE is attempted; a retry
will only retry COMPLETE and will never publish the same job again.
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import subprocess

def _kwai_hidden_kwargs(kwargs):
    """Preserve existing options; console children must be silent on Windows."""
    import os
    if os.name == "nt":
        kwargs["creationflags"] = kwargs.get("creationflags", 0) | subprocess.CREATE_NO_WINDOW
        info = kwargs.get("startupinfo") or subprocess.STARTUPINFO()
        info.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        info.wShowWindow = subprocess.SW_HIDE
        kwargs["startupinfo"] = info
    return kwargs


def _kwai_hidden_run(*args, **kwargs):
    return subprocess.run(*args, **_kwai_hidden_kwargs(kwargs))


def _kwai_hidden_popen(*args, **kwargs):
    return subprocess.Popen(*args, **_kwai_hidden_kwargs(kwargs))


import sys
import tempfile
import time
import urllib.request
import unicodedata

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import android_executor_router as routing
from android_device_adapters import AndroidExecutorRouter, ensure_memu_transport

STATE_PATH = pathlib.Path(os.getenv("ANTHARES_ANDROID_HEALTH_STATE", str(ROOT / ".state" / "android-device-health.json")))
ACK_PATH = pathlib.Path(os.getenv("ANTHARES_ANDROID_ACK_STATE", str(ROOT / ".state" / "android-publish-ack.json")))
PHYSICAL_SAFE = ROOT / "tools" / "kwai_native_cortes.py"
MEMU_SAFE = ROOT / "tools" / "kwai_memu_queue_safe.py"

DEVICE_PATTERNS = re.compile(
    r"(?:\badb\b|device offline|no devices?|transport|uiautomator|profile-tab-missing|editor-screen-active|ui-surface-unexpected|"
    r"activity.*missing|control.*missing|not installed|package.*missing|timeout|timed out|"
    r"connection.*closed|broken pipe)", re.I
)
NON_FAILOVER_PATTERNS = re.compile(
    r"(?:policy|privacy|copyright|content|human-verification|captcha|verification|required|"
    r"auth-required|identity-unverified|account|ban|suspend|rate.?limit)", re.I
)
UNCERTAIN_PATTERNS = re.compile(
    r"(?:UNCERTAIN|PUBLISH_REQUESTED|COMMITTING|READY.*commit|post-request|publish.*clicked)", re.I
)


def required(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"{name}-missing")
    return value


def load_json_file(path: pathlib.Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def save_json_file(path: pathlib.Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    tmp.replace(path)


def load_health() -> dict:
    return load_json_file(STATE_PATH)


def save_health(value: dict) -> None:
    save_json_file(STATE_PATH, value)


def load_ack_state() -> dict:
    return load_json_file(ACK_PATH)


def save_ack_state(value: dict) -> None:
    save_json_file(ACK_PATH, value)


def merge_health(probes: dict, history: dict) -> dict:
    out = {}
    for key, probe in probes.items():
        row = dict(probe)
        old = history.get(key, {}) if isinstance(history.get(key), dict) else {}
        row["consecutive_failures"] = int(old.get("consecutive_failures", 0) or 0)
        row["last_failure_class"] = str(old.get("last_failure_class", "") or "")
        row["degraded"] = bool(old.get("degraded", False))
        # Old transport failures expire after recovery and a successful live probe.
        age = time.time() - float(old.get('last_failure_at', 0) or 0)
        if key == 'physical_android' and probe.get('healthy') is True and probe.get('ready') is True and age > 300:
            row['consecutive_failures'] = 0
            row['last_failure_class'] = ''
            row['degraded'] = False
        out[key] = row
    return out


def record_result(history: dict, executor: str, success: bool, failure_class: str = "", detail: str = "") -> dict:
    row = history.setdefault(executor, {})
    if success:
        row.update({"consecutive_failures": 0, "last_failure_class": "", "degraded": False})
        row["last_success_at"] = int(time.time())
    else:
        count = int(row.get("consecutive_failures", 0) or 0) + 1
        row.update({"consecutive_failures": count, "last_failure_class": failure_class})
        if failure_class in routing.DEVICE_FAILURES and count >= 3:
            row["degraded"] = True
        row["last_failure_at"] = int(time.time())
        row["last_error"] = detail[-1200:]
    save_health(history)
    return history


def classify_failure(text: str, rc: int) -> str:
    # A confirmed native Android pre-commit transport timeout returns rc=75.
    # Stage log 'PUSH_REQUIRED' may contain the word 'required', which must
    # never be mistaken for a platform rule/security refusal.
    if rc==75 and 'KWAI_UP_STATE=FAILED ERROR=timeout' in text:
        return 'device'
    if UNCERTAIN_PATTERNS.search(text):
        return "uncertain"
    if NON_FAILOVER_PATTERNS.search(text):
        return "platform"
    if DEVICE_PATTERNS.search(text) or rc in {70, 71, 72, 75, 79}:
        return "device"
    return "platform"


def download_media(url: str) -> pathlib.Path:
    # Use the already-installed Windows curl.exe: Python's legacy urlopen may
    # block indefinitely before reaching the phone's existing MediaStore.
    from urllib.parse import urlsplit
    u=urlsplit(url)
    if (u.scheme!="https" or u.hostname not in {"anthares.us","www.anthares.us"}
            or u.username or u.password or u.port
            or not u.path.startswith("/wp-content/uploads/anthares-clips/")
            or not u.path.endswith(".mp4")):
        raise RuntimeError("KWAI_MEDIA_SOURCE_NOT_ALLOWED")
    folder=pathlib.Path(tempfile.mkdtemp(prefix="anthares-kwai-device-"))
    target=folder/"upload.mp4"
    command=["curl.exe","--fail","--location","--silent","--show-error",
             "--connect-timeout","8","--max-time","65","--retry","1",
             "--output",str(target),url]
    proc=_kwai_hidden_run(command,capture_output=True,text=True,timeout=78)
    if proc.returncode or not target.is_file() or target.stat().st_size<1024:
        raise RuntimeError("KWAI_MEDIA_DOWNLOAD_FAILED:"+str(proc.returncode))
    return target

def source_ms(name: str) -> int:
    raw = required(name)
    try:
        return int(round(float(raw) * 1000.0))
    except ValueError as exc:
        raise RuntimeError(f"{name}-invalid") from exc



def _anthares_social_caption(value: str) -> str:
    # Legenda com maximo de 150 caracteres, URL literal e marca no final.
    suffix = " - Universo Anthares"
    site = "www.anthares.us"
    original = " ".join(str(value or "").split())
    original = re.sub(r"\s*(?:[●•|–—-]\s*)?Universo Anthares\s*$", "", original, flags=re.I)
    original = re.sub(r"(?i)(?:https?://)?(?:www\.)?anthares\.us/?", "", original).strip(" .,;:-")
    # The authorized physical HID keyboard uses the invariant ASCII layout.
    # Keep the expected caption identical to the exact text typed/read back.
    original = "".join(c for c in unicodedata.normalize("NFKD", original)
                       if not unicodedata.combining(c))
    if not original:
        raise RuntimeError("kwai_caption_title_missing")
    room = 150 - len(site) - len(suffix) - 1
    title = original[:room].rstrip(" .,;:-")
    return title + " " + site + suffix


def kwai_caption_env() -> dict:
    # Owner's Kwai-only rule (2026-12-27): blank by default on both Android
    # routes. Existing immutable nonblank reservations must explicitly use the
    # legacy value until reconciled; never silently rewrite their identity.
    mode=os.getenv("ANTHARES_KWAI_CAPTION_OPTIONAL","1")
    if mode not in ("0","1"):raise RuntimeError("kwai_caption_policy_invalid")
    return {"ANTHARES_KWAI_CAPTION_OPTIONAL":mode,
            "KWAI_UP_CAPTION_OPTIONAL":mode,
            "KWAI_UP_CAPTION":"" if mode=="1" else _anthares_social_caption(os.getenv("KWAI_VIDEO_TITLE",""))}


def physical_env(media: pathlib.Path) -> dict:
    env = os.environ.copy()
    port=os.getenv("ANTHARES_PHYSICAL_ADB_PORT","5037")
    env["ADB_SERVER_SOCKET"] = "tcp:127.0.0.1:"+port
    env["ADB_SERVER_PORT"] = port
    serial = required("ANTHARES_PHYSICAL_ADB_SERIAL")
    env.update({
        "KWAI_UP_JOB_ID": required("KWAI_QUEUE_JOB_ID"),
        "KWAI_UP_SOURCE_ID": required("KWAI_SOURCE_ID"),
        "KWAI_UP_START_MS": str(source_ms("KWAI_SOURCE_START")),
        "KWAI_UP_END_MS": str(source_ms("KWAI_SOURCE_END")),
        "KWAI_UP_MEDIA": str(media),
        "KWAI_UP_ADB_SERIAL": serial,
        "KWAI_UP_PACKAGE": os.getenv("ANTHARES_PHYSICAL_KWAI_PACKAGE", "com.kwai.video" if os.getenv("KWAI_EXPECTED_ACCOUNT", "").strip().lstrip("@").lower()=="universoanthares" else "kwai.lite.video"),
        "KWAI_UP_EXPECTED_ACCOUNT": os.getenv("KWAI_EXPECTED_ACCOUNT", "lucasrosalem"),
        **kwai_caption_env(),
    })
    adb = os.getenv("ANTHARES_ADB", "").strip()
    if adb:
        env["PATH"] = str(pathlib.Path(adb).parent) + os.pathsep + env.get("PATH", "")
    return env


def run_process(args: list[str], env: dict, timeout: int = 420) -> tuple[int, str]:
    p = _kwai_hidden_run(args, cwd=str(ROOT), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=timeout, check=False)
    out = p.stdout or ""
    if out:
        print(out, end="" if out.endswith("\n") else "\n", flush=True)
    return p.returncode, out


def callback_argv(kind: str) -> list[str]:
    name = f"ANTHARES_QUEUE_{kind.upper()}_COMMAND_JSON"
    raw = required(name)
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"{name}-invalid-json") from exc
    if not isinstance(value, list) or not value or not all(isinstance(x, str) and x for x in value):
        raise RuntimeError(f"{name}-must-be-json-argv")
    return value


def queue_callback(kind: str, executor: str) -> tuple[bool, str]:
    env = os.environ.copy()
    env["ANTHARES_SELECTED_EXECUTOR"] = executor
    env["ANTHARES_QUEUE_CALLBACK_KIND"] = kind
    try:
        rc, out = run_process(callback_argv(kind), env, timeout=60)
    except (RuntimeError, OSError, subprocess.SubprocessError) as exc:
        return False, str(exc)
    return rc == 0, out


def mark_pending_ack(job_id: str, executor: str) -> None:
    state = load_ack_state()
    state[job_id] = {
        "state": "published_pending_ack",
        "executor": executor,
        "published_at": int(time.time()),
        "lease_generation": int(os.getenv("KWAI_LEASE_GENERATION", "0")),
    }
    save_ack_state(state)


def mark_acknowledged(job_id: str) -> None:
    state = load_ack_state()
    row = state.setdefault(job_id, {})
    row["state"] = "completed_acknowledged"
    row["acknowledged_at"] = int(time.time())
    save_ack_state(state)


def retry_pending_ack(job_id: str) -> int | None:
    state = load_ack_state()
    row = state.get(job_id)
    if not isinstance(row, dict) or row.get("state") != "published_pending_ack":
        return None
    executor = str(row.get("executor") or "unknown")
    print(f"KWAI_DEVICE_STATE=PUBLISHED_PENDING_ACK EXECUTOR={executor}", flush=True)
    ok, detail = queue_callback("complete", executor)
    if ok:
        mark_acknowledged(job_id)
        print(f"KWAI_DEVICE_STATE=VERIFIED_ACK_REPAIRED EXECUTOR={executor}", flush=True)
        return 0
    print("KWAI_DEVICE_STATE=PUBLISHED_PENDING_ACK COMPLETE_CALLBACK_FAILED", flush=True)
    if detail:
        print(detail[-1200:], flush=True)
    return 91


def run_physical_prepare(media: pathlib.Path) -> tuple[bool, str, str, dict]:
    env = physical_env(media)
    rc, out = run_process([sys.executable, str(PHYSICAL_SAFE), "prepare"], env)
    if rc != 0 or "KWAI_UP_STATE=READY_TO_PUBLISH" not in out:
        return False, classify_failure(out, rc), out, env
    return True, "", out, env


def run_physical_commit(env: dict, prepare_out: str) -> tuple[bool, str, str]:
    try:
        rc, commit_out = run_process([sys.executable, str(PHYSICAL_SAFE), "commit"], env)
    except subprocess.TimeoutExpired:
        return False, "uncertain", prepare_out + "\nKWAI_UP_STATE=UNCERTAIN COMMIT_TIMEOUT_AFTER_STARTED"
    combined = prepare_out + "\n" + commit_out
    if rc != 0 or "KWAI_UP_STATE=VERIFIED" not in commit_out:
        return False, "uncertain", combined
    return True, "", combined


def verify_memu_standby_identity() -> bool:
    """Prove MEmu Kwai profile before standby promotion; never assume auth."""
    serial = os.getenv("ANTHARES_MEMU_ADB_SERIAL", "127.0.0.1:21543")
    env = os.environ.copy()
    env["KWAI_UP_ADB_SERIAL"] = serial
    env["KWAI_UP_PACKAGE"] = "com.kwai.video"
    env["KWAI_UP_EXPECTED_ACCOUNT"] = os.getenv("KWAI_EXPECTED_ACCOUNT", "lucasrosalem")
    adb = os.getenv("ANTHARES_ADB", "").strip()
    if adb:
        env["PATH"] = str(pathlib.Path(adb).parent) + os.pathsep + env.get("PATH", "")
    if not ensure_memu_transport(adb or 'adb', serial):
        return False
    port = os.environ.get('ANTHARES_MEMU_ADB_PORT','5037')
    env.update(ANTHARES_MEMU_ADB_PORT=port, ADB_SERVER_PORT=port, ADB_SERVER_SOCKET='tcp:127.0.0.1:'+port)
    script = ROOT / "kwai-up" / "kwai_up_safe.py"
    if not script.is_file():
        return False
    for attempt in range(1, 3):
        try:
            result = _kwai_hidden_run([sys.executable, str(script), "auth"], cwd=str(ROOT),
                                    env=env, capture_output=True, text=True, timeout=95, check=False)
            output = result.stdout or ""
            verified = (
                result.returncode == 0
                and "AUTHENTICATED_IDENTITY" in output
                and env["KWAI_UP_EXPECTED_ACCOUNT"].lower().lstrip("@") in output.lower()
            )
            if verified:
                os.environ["ANTHARES_MEMU_KWAI_AUTHENTICATED"] = "true"
                print("KWAI_MEMU_STANDBY_IDENTITY=VERIFIED ATTEMPT=" + str(attempt), flush=True)
                return True
            print("KWAI_MEMU_STANDBY_AUTH_RETRY ATTEMPT=" + str(attempt)
                  + " RC=" + str(result.returncode), flush=True)
        except (OSError, subprocess.SubprocessError):
            print("KWAI_MEMU_STANDBY_AUTH_RETRY ATTEMPT=" + str(attempt)
                  + " ERROR=probe_unavailable", flush=True)
        if attempt == 1:
            time.sleep(3)
    print("KWAI_MEMU_STANDBY_IDENTITY=NOT_VERIFIED", flush=True)
    return False


def memu_publisher() -> pathlib.Path:
    raw = os.getenv("ANTHARES_MEMU_PUBLISHER_PATH", "").strip()
    if raw:
        return pathlib.Path(raw)
    return pathlib.Path(r"C:\Users\Lucas\anthares-clipper\fallback\memu\kwai_memu_publish.py")


def run_memu(media: pathlib.Path) -> tuple[bool, str, str]:
    publisher = memu_publisher()
    if not publisher.is_file():
        return False, "offline", f"MEmu publisher missing: {publisher}"
    env = os.environ.copy()
    env.update({
        "ATD_PUBLISH_MODE": "publish-local",
        "ATD_KWAI_MEDIA": str(media),
        "ATD_KWAI_CAPTION": os.getenv("KWAI_VIDEO_TITLE", ""),
    })
    if os.getenv("ANTHARES_MEMU_VM", "").strip():
        env["ATD_KWAI_VM"] = os.environ["ANTHARES_MEMU_VM"].strip()
    rc, out = run_process([sys.executable, str(publisher)], env, timeout=480)
    if rc == 0 and "KWAI_MEMU_PUBLISH=OK" in out:
        return True, "", out
    if re.search(r"toque em Publicar|publicação confirmada|após o toque|KWAI_MEMU_PUBLISH", out, re.I):
        return False, "uncertain", out
    return False, classify_failure(out, rc), out


def memu_caption_input(value: str) -> str:
    # Android 'adb shell input text' cannot reliably inject accented letters,
    # curly quotes or shell metacharacters. The original title remains in WP;
    # the MEmu UI receives a verified ASCII variant.
    normalized=unicodedata.normalize('NFKD', str(value or ''))
    permitted='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 #'
    clean=''.join(c for c in normalized if c in permitted)
    return ' '.join(clean.split())[:120] or 'Universo Anthares'


def prepare_memu(media):
    env=os.environ.copy()
    if (kwai_caption_env()['KWAI_UP_CAPTION_OPTIONAL']=='1'
            and os.getenv('ANTHARES_KWAI_CAPTIONLESS_CALLBACK_CONTRACT')!='source_frame_v1'):
        return False,'kwai_captionless_callback_not_proven',env
    port = os.environ.get('ANTHARES_MEMU_ADB_PORT','5037')
    if port not in ('5037','5038'):
        return False, 'invalid MEmu ADB port', env
    env.update(ANTHARES_MEMU_ADB_PORT=port, ADB_SERVER_PORT=port, ADB_SERVER_SOCKET='tcp:127.0.0.1:'+port)
    job=required('KWAI_QUEUE_JOB_ID')
    env.update({'KWAI_UP_JOB_ID':job,'KWAI_UP_MEDIA':str(media),
        'KWAI_UP_ADB_SERIAL':required('ANTHARES_MEMU_ADB_SERIAL'),
        'KWAI_UP_PACKAGE':'com.kwai.video',
        'KWAI_UP_EXPECTED_ACCOUNT':os.getenv('KWAI_EXPECTED_ACCOUNT','lucasrosalem'),
        **kwai_caption_env(),
        'KWAI_UP_UIAUTOMATOR_JAR':os.getenv('ANTHARES_MEMU_UIAUTOMATOR_JAR', r'D:\AntharsWork\temp\anthares-kwai-ui-bridge\kwai-uiautomator-driver.jar'),
        'KWAI_UP_MEDIA_SHA256':os.getenv('KWAI_MEDIA_SHA256',''),
        'KWAI_UP_ARTIFACT_DIR':str(ROOT/'.state'/'kwai-memu-evidence'/re.sub(r'[^A-Za-z0-9._-]+','_',job)[-100:])})
    # Preferred UTF-8 input through the installed, active ADBKeyboard.
    env['KWAI_UP_CAPTION_INPUT_METHOD']='adbkeyboard'
    adb=os.getenv('ANTHARES_ADB','').strip()
    if adb:env['PATH']=str(pathlib.Path(adb).parent)+os.pathsep+env.get('PATH','')
    # Retry pre-publication gallery discovery only; commit is never retried here.
    for attempt in range(1, 5):
        rc,out=run_process([sys.executable,str(MEMU_SAFE),'prepare'],env,timeout=600)
        if rc==0 and 'KWAI_UP_STATE=READY_TO_PUBLISH' in out:
            return True,out,env
        if attempt < 4 and any(marker in out.lower() for marker in ('media-not-found','mediastore-not-dedicated','gallery-not-found','video-not-found')):
            time.sleep(8)
            continue
        return False,out,env
    return False,out,env


def commit_memu(env):
    rc,out=run_process([sys.executable,str(MEMU_SAFE),'commit'],env,timeout=480)
    return rc==0 and 'KWAI_UP_STATE=VERIFIED' in out,out


def finalize_verified_publish(job_id: str, executor: str, source_media: pathlib.Path | None=None) -> int:
    mark_pending_ack(job_id, executor)
    if executor=="physical_android" and source_media is not None:
        # The short-lived downloaded MP4 is removed after this process exits.
        # Persist only the canonical source URL so a delayed Kwai public
        # profile update can still be independently matched and acknowledged.
        path=ROOT/".state"/"kwai-native-cortes"/(re.sub(r"[^A-Za-z0-9._-]+","_",job_id)[-100:]+".json")
        state=load_json_file(path)
        if state.get("job_id")!=job_id or state.get("publication_attempted") is not True:
            raise RuntimeError("KWAI_POST_STATE_INVALID_FOR_RECOVERY")
        state["source_video_url"]=required("KWAI_VIDEO_URL")
        save_json_file(path,state)
        # The device is still on the exact, newly posted Kwai detail page.
        # Copy its official share URL through the authorized HID and existing
        # Chrome clipboard control, without installing a receiver application.
        short_helper=ROOT/"tools"/"kwai_phone_share_clipboard.py"
        copy=_kwai_hidden_run([sys.executable,str(short_helper),job_id],
            capture_output=True,text=True,timeout=110)
        print(("KWAI_PUBLIC_SHARE_COPIED=PASS" if copy.returncode==0 else
               "KWAI_PUBLIC_SHARE_COPY_PENDING")+" "+str((copy.stdout or "")[-230:]),flush=True)
        proof=ROOT/"tools"/"kwai_physical_public_proof.py"
        proc=_kwai_hidden_run([sys.executable,str(proof),job_id,str(source_media)],
            capture_output=True,text=True,timeout=350)
        if proc.returncode!=0 or "KWAI_PUBLIC_VIDEO_PROVEN" not in (proc.stdout or ""):
            print("KWAI_PHYSICAL_PUBLIC_PROOF_PENDING "+str((proc.stdout or proc.stderr or "")[-400:]),flush=True)
            return 91
        print("KWAI_PHYSICAL_PUBLIC_PROOF_AUTO=OK",flush=True)
    ok, detail = queue_callback("complete", executor)
    if ok:
        mark_acknowledged(job_id)
        print(f"KWAI_DEVICE_STATE=VERIFIED EXECUTOR={executor}", flush=True)
        return 0
    print(f"KWAI_DEVICE_STATE=PUBLISHED_PENDING_ACK EXECUTOR={executor}", flush=True)
    if detail:
        print(detail[-1200:], flush=True)
    return 91


def main() -> int:
    job_id = required("KWAI_QUEUE_JOB_ID")
    repaired = retry_pending_ack(job_id)
    if repaired is not None:
        return repaired

    url = required("KWAI_VIDEO_URL")
    history = load_health()
    exclusive=os.getenv("ANTHARES_KWAI_PHYSICAL_PRIMARY_EXCLUSIVE","0")=="1"
    manifest = routing.load_manifest()
    if exclusive:
        # The canonical daemon already passed the live phone preflight before
        # leasing. The native phone prepare re-checks the app identity. Do not
        # invoke standby MEmu or recovery subprocesses on the primary route.
        if not os.getenv("ANTHARES_PHYSICAL_ADB_SERIAL") or (
            os.getenv("ANTHARES_PHYSICAL_KWAI_AUTHENTICATED")!="true"):
            print("KWAI_DEVICE_STATE=PHYSICAL_PRECHECK_REQUIRED",flush=True)
            return 75
        probes={}
        state={}
        selected="physical_android"
    else:
        probes = AndroidExecutorRouter().status()
        state = merge_health(probes, history)
        selected = routing.choose(manifest, state, workload="kwai_publish")
    if not exclusive and not selected and routing._primary_allows_memufailover(manifest, state):
        # A physically connected phone may have an unusable/sleeping UI.
        # Probe the MEmu account before taking a lease through the irreversible
        # STARTED fence. The profile check cannot publish media.
        if verify_memu_standby_identity():
            probes = AndroidExecutorRouter().status()
            state = merge_health(probes, history)
            selected = routing.choose(manifest, state, workload="kwai_publish")
    # Explicitly selected approved MEmu4 route while the physical publisher
    # cannot guarantee caption correctness. Require live auth and health proof.
    if os.getenv("ANTHARES_KWAI_FORCE_MEMU", "").strip() == "1":
        if not verify_memu_standby_identity():
            print("KWAI_MEMU_PREFERRED_BLOCKED_ACCOUNT_NOT_VERIFIED", flush=True)
            return 75
        confirmed = AndroidExecutorRouter().status().get("memu_android", {})
        if not all(confirmed.get(k) is True
                   for k in ("online", "healthy", "ready", "authenticated")):
            print("KWAI_MEMU_PREFERRED_BLOCKED_HEALTH_NOT_PROVEN", flush=True)
            return 75
        selected = "memu_android"
        print("KWAI_EXECUTOR_PREFERENCE=MEMU_INDEPENDENT_IDENTITY_PROVEN", flush=True)
    print("KWAI_DEVICE_ROUTER_SELECTED=" + (selected or "NONE"), flush=True)
    if not selected:
        print("KWAI_DEVICE_STATE=QUEUED_NO_EXECUTOR", flush=True)
        return 75

    media = download_media(url)
    try:
        physical_env_data = None
        prepare_out = ""
        if selected == "physical_android":
            prepared, failure_class, detail, physical_env_data = run_physical_prepare(media)
            if not prepared:
                history = record_result(history, "physical_android", False, failure_class, detail)
                if failure_class == "uncertain":
                    print("KWAI_DEVICE_STATE=UNCERTAIN EXECUTOR=physical_android", flush=True)
                    return 90
                if failure_class not in routing.DEVICE_FAILURES:
                    print(f"KWAI_DEVICE_STATE=FAILED_NO_FAILOVER CLASS={failure_class}", flush=True)
                    return 80
                if os.getenv("ANTHARES_KWAI_PHYSICAL_PRIMARY_EXCLUSIVE","0")=="1":
                    print("KWAI_DEVICE_STATE=PHYSICAL_PREPARE_BLOCKED_NO_MEMU_SWITCH", flush=True)
                    return 81
                verify_memu_standby_identity()
                probes2 = AndroidExecutorRouter().status()
                state2 = merge_health(probes2, history)
                selected2 = routing.choose(manifest, state2, workload="kwai_publish")
                if selected2 != "memu_android":
                    print("KWAI_DEVICE_STATE=PHYSICAL_FAILED_MEMU_NOT_ELIGIBLE", flush=True)
                    return 81
                selected = selected2
            else:
                prepare_out = detail

        memu_env_data=None
        if selected == 'memu_android':
            prepared,detail,memu_env_data=prepare_memu(media)
            if not prepared:
                print('KWAI_DEVICE_STATE=FAILED_MEMU_PREPARE_NO_PUBLICATION',flush=True)
                return 82

        # Central STARTED is the fence immediately before any irreversible action.
        started, started_detail = queue_callback("started", selected)
        if not started:
            print(f"KWAI_DEVICE_STATE=START_FENCE_FAILED EXECUTOR={selected}", flush=True)
            if started_detail:
                print(started_detail[-1200:], flush=True)
            return 84

        if selected == "physical_android":
            ok, failure_class, detail = run_physical_commit(physical_env_data, prepare_out)
            history = record_result(history, "physical_android", ok, failure_class, detail)
            if not ok:
                print("KWAI_DEVICE_STATE=UNCERTAIN EXECUTOR=physical_android", flush=True)
                return 90
            return finalize_verified_publish(job_id, "physical_android", media)

        if selected == "memu_android":
            ok, detail = commit_memu(memu_env_data)
            failure_class='' if ok else 'uncertain'
            record_result(history, "memu_android", ok, failure_class, detail)
            if ok:
                rc = finalize_verified_publish(job_id, "memu_android")
                if rc == 0:
                    print("KWAI_DEVICE_FAILOVER=1", flush=True)
                return rc
            if failure_class == "uncertain":
                print("KWAI_DEVICE_STATE=UNCERTAIN EXECUTOR=memu_android", flush=True)
                return 90
            print(f"KWAI_DEVICE_STATE=FAILED EXECUTOR=memu_android CLASS={failure_class}", flush=True)
            return 82

        print(f"KWAI_DEVICE_STATE=DELEGATED_REMOTE EXECUTOR={selected}", flush=True)
        return 83
    finally:
        try:
            media.unlink(missing_ok=True)
            media.parent.rmdir()
        except OSError:
            pass


if __name__ == "__main__":
    raise SystemExit(main())
