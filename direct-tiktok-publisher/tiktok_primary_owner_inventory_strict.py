"""Read-only owner public inventory using the existing encrypted primary vault.
No Neon, no session export/refresh, no posting, no CAPTCHA intervention.
A complete PUBLIC inventory does not prove absence of private/scheduled effects.
"""
from __future__ import annotations
import hashlib,json,re,time,os,pathlib,argparse
from urllib.parse import urlsplit,parse_qs
ACCOUNT="universo.anthares"
ID=re.compile(r"^[0-9]{12,25}$")
STOP_CODES=frozenset(["EXACT_OWNER_PROFILE_METADATA_MISSING","WRONG_OWNER_POST_LIST","UNREADABLE_OR_INCOMPLETE_POST_LIST","CURSOR_UNVERIFIED","ITEM_OWNER_OR_FIELDS_UNVERIFIED","CURSOR_NO_PROGRESS","PUBLIC_COUNT_UNVERIFIED","CONFLICTING_PAGE_READBACK","PAGINATION_COVERAGE_INCOMPLETE","CONFLICTING_ITEM_READBACK","PROFILE_COUNT_AND_PAGINATION_MISMATCH","PRIMARY_ACCOUNT_REQUIRED","POST_LIST_HTTP","POST_LIST_UNREADABLE","TIKTOK_CHALLENGE_STOP","PRIMARY_AUTH_SESSION_MISSING","PRIMARY_CURRENT_USER_IDENTITY_NOT_PROVEN","PRIMARY_OWN_PROFILE_REDIRECT_NOT_PROVEN","EXACT_PROFILE_NAVIGATION_NOT_PROVEN","PUBLIC_OWNER_PAGINATION_NOT_PROVEN"])
class Stop(RuntimeError):pass
def safe_stop_code(exc):
    if isinstance(exc,Stop) and len(exc.args)==1 and isinstance(exc.args[0],str) and exc.args[0] in STOP_CODES:
        return exc.args[0]
    return "UNCLASSIFIED_RUNTIME_ERROR"
def req(ok,why):
    if not ok:raise Stop(why)
def owner_metadata(hydration):
    scope=hydration.get("__DEFAULT_SCOPE__") or {}
    row=(scope.get("webapp.user-detail") or {}).get("userInfo") or {}
    user,stats=row.get("user") or {},row.get("stats") or {}
    req(str(user.get("uniqueId","")).casefold()==ACCOUNT and isinstance(user.get("secUid"),str) and user["secUid"]
        and type(stats.get("videoCount")) is int and stats["videoCount"]>=0,"EXACT_OWNER_PROFILE_METADATA_MISSING")
    return user["secUid"],stats["videoCount"]
def parse_page(url,payload,sec_uid):
    u=urlsplit(url);q=parse_qs(u.query)
    req(u.scheme=="https" and u.hostname=="www.tiktok.com" and u.path=="/api/post/item_list/"
        and q.get("secUid")==[sec_uid] and len(q.get("cursor",[]))==1,"WRONG_OWNER_POST_LIST")
    req(isinstance(payload,dict) and payload.get("statusCode")==0 and isinstance(payload.get("itemList"),list)
        and type(payload.get("hasMore")) in (bool,int) and payload["hasMore"] in (0,1),
        "UNREADABLE_OR_INCOMPLETE_POST_LIST")
    start=str(q["cursor"][0]);end=str(payload.get("cursor",""))
    req(start.isdigit() and end.isdigit(),"CURSOR_UNVERIFIED")
    rows=[]
    for item in payload["itemList"]:
        req(isinstance(item,dict) and ID.fullmatch(str(item.get("id") or ""))
            and isinstance(item.get("author"),dict)
            and str(item["author"].get("uniqueId","")).casefold()==ACCOUNT
            and item["author"].get("secUid")==sec_uid
            and type(item.get("createTime")) is int and isinstance(item.get("desc"),str),
            "ITEM_OWNER_OR_FIELDS_UNVERIFIED")
        rows.append({"id":str(item["id"]),"caption":item["desc"],"create_time":item["createTime"]})
    req(not payload["hasMore"] or (rows and int(end)>int(start)),"CURSOR_NO_PROGRESS")
    return {"start":start,"end":end,"more":bool(payload["hasMore"]),"rows":rows}
def complete_inventory(pages,count):
    req(type(count) is int and count>=0,"PUBLIC_COUNT_UNVERIFIED")
    by_cursor={}
    for p in pages:
        old=by_cursor.get(p["start"])
        req(old is None or old==p,"CONFLICTING_PAGE_READBACK")
        by_cursor[p["start"]]=p
    cursor="0";seen=set();out={}
    while True:
        req(cursor not in seen and cursor in by_cursor,"PAGINATION_COVERAGE_INCOMPLETE")
        seen.add(cursor);p=by_cursor[cursor]
        for row in p["rows"]:
            req(row["id"] not in out or out[row["id"]]==row,"CONFLICTING_ITEM_READBACK")
            out[row["id"]]=row
        if not p["more"]:break
        cursor=p["end"]
    req(len(out)==count,"PROFILE_COUNT_AND_PAGINATION_MISMATCH")
    return sorted(out.values(),key=lambda x:x["id"])
def read_owner():
    # The existing encrypted authority returns state inside this process only.
    # Never print, persist, transfer or refresh it.
    from tiktok_session_authority import load_canonical_state
    import tiktok_worker as tw
    from playwright.sync_api import sync_playwright
    req(os.environ.get("EXPECTED_TIKTOK_USERNAME",ACCOUNT).strip().lstrip("@").casefold()==ACCOUNT,"PRIMARY_ACCOUNT_REQUIRED")
    state,authority=load_canonical_state()
    tw.EXPECTED_USERNAME=ACCOUNT
    observations=[];errors=[]
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True,args=["--no-sandbox","--disable-dev-shm-usage","--disable-gpu"])
        context=browser.new_context(storage_state=state,locale="pt-BR",viewport={"width":1440,"height":1000})
        page=context.new_page()
        def response(res):
            u=urlsplit(res.url)
            if u.hostname=="www.tiktok.com" and u.path=="/api/post/item_list/":
                try:
                    if res.status!=200:raise Stop("POST_LIST_HTTP")
                    observations.append((res.url,res.json()))
                except Exception:errors.append("POST_LIST_UNREADABLE")
        page.on("response",response)
        try:
            page.goto("https://www.tiktok.com/foryou",wait_until="domcontentloaded",timeout=45000)
            if tw.challenge_detected(page):raise Stop("TIKTOK_CHALLENGE_STOP")
            req(tw.auth_cookie_names({"cookies":context.cookies("https://www.tiktok.com")})
                and not tw.login_visible(page),"PRIMARY_AUTH_SESSION_MISSING")
            raw=page.locator("#__UNIVERSAL_DATA_FOR_REHYDRATION__").text_content(timeout=5000)
            current=(json.loads(raw or "{}").get("__DEFAULT_SCOPE__") or {}).get("webapp.app-context") or {}
            req(str((current.get("user") or {}).get("uniqueId","")).casefold()==ACCOUNT,
                "PRIMARY_CURRENT_USER_IDENTITY_NOT_PROVEN")
            # Own-profile redirect, never arbitrary @ links on For You.
            page.goto("https://www.tiktok.com/profile",wait_until="domcontentloaded",timeout=30000)
            page.wait_for_timeout(1200)
            req(not tw.challenge_detected(page) and urlsplit(page.url).hostname=="www.tiktok.com"
                and urlsplit(page.url).path.rstrip("/") == "/@"+ACCOUNT,"PRIMARY_OWN_PROFILE_REDIRECT_NOT_PROVEN")
            page.goto("https://www.tiktok.com/@"+ACCOUNT,wait_until="domcontentloaded",timeout=45000)
            page.wait_for_timeout(2500)
            req(not tw.challenge_detected(page),"TIKTOK_CHALLENGE_STOP")
            req(urlsplit(page.url).hostname=="www.tiktok.com" and urlsplit(page.url).path.rstrip("/") == "/@"+ACCOUNT,
                "EXACT_PROFILE_NAVIGATION_NOT_PROVEN")
            raw=page.locator("#__UNIVERSAL_DATA_FOR_REHYDRATION__").text_content(timeout=5000)
            sec_uid,count=owner_metadata(json.loads(raw or "{}"))
            # Ordinary page scrolling only. No hidden signed-request generation,
            # CAPTCHA evasion, alternate identity or invented cursor request.
            deadline=time.monotonic()+120
            while time.monotonic()<deadline:
                req(not tw.challenge_detected(page),"TIKTOK_CHALLENGE_STOP")
                relevant=[]
                for url,payload in observations:
                    if parse_qs(urlsplit(url).query).get("secUid")!=[sec_uid]:continue
                    relevant.append(parse_page(url,payload,sec_uid))
                try:
                    rows=complete_inventory(relevant,count)
                    return {"account":ACCOUNT,"identity_verified":True,"complete_public_inventory":True,
                            "historical_absence_authorized":False,"requires_independent_ledger":True,
                            "public_count":count,"observed_at_epoch":int(time.time()),"rows":rows}
                except Stop:pass
                page.mouse.wheel(0,1600);page.wait_for_timeout(1200)
            raise Stop("PUBLIC_OWNER_PAGINATION_NOT_PROVEN")
        finally:
            context.close();browser.close()
def main():
    parser=argparse.ArgumentParser();parser.add_argument("--output")
    args=parser.parse_args();result=read_owner()
    raw=json.dumps(result,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()
    if args.output:
        p=pathlib.Path(args.output)
        with p.open("xb") as f:f.write(raw)
    print("TIKTOK_PRIMARY_PUBLIC_HISTORY_VERIFIED",result["public_count"],hashlib.sha256(raw).hexdigest(),flush=True)
    print("TIKTOK_PRIMARY_PRIVATE_SCHEDULED_AND_CANONICAL_LEDGER_NOT_PROVEN",flush=True)
if __name__=="__main__":
    try:main()
    except Exception as exc:print("TIKTOK_PRIMARY_OWNER_READONLY_STOP",safe_stop_code(exc),flush=True);raise SystemExit(91)
