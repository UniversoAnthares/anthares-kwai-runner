"""Queue adapter for the existing full-Kwai publisher with durable post proof.

PREPARE is reversible. COMMIT is called only after the central STARTED fence.
Unlike the legacy local-test adapter, success requires identity and a new profile
card, and writes the same proof contract consumed by the central acknowledgement.
"""
import importlib.util
import json
import os
from pathlib import Path
import re
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('memu_existing_safe', ROOT/'kwai-up'/'kwai_up_safe.py')
safe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(safe)
ku = safe.ku


def proof_path(job):
    name = re.sub(r'[^A-Za-z0-9._-]+', '_', job)[-100:]
    return ROOT/'.state'/'kwai-native-cortes'/(name+'.json')


def save_proof(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
    temporary.replace(path)


class QueuePublisher(safe.SafePublisher):
    @staticmethod
    def _caption_key(value):
        return ''.join(c for c in ku.unicodedata.normalize('NFKD',value).casefold() if c.isalnum())

    def prepare(self):
        # Never force-stop a possibly still uploading Kwai process, even before
        # a new job; read-only navigation and the fenced queue remain mandatory.
        if self.probe()!=0:return 20
        self.verify_identity(force_stop=False)
        return ku.Publisher.prepare(self)

    def profile_fingerprints(self,stage,cold):
        # Preserve running Kwai. Fingerprints are only diagnostic screenshots.
        fingerprints=super().profile_fingerprints(stage,False)
        if stage=='20-before':
            self.profile_before_url=self.capture_first_profile_post(require_caption=False)
            print('KWAI_BASELINE_PUBLIC_POST_CAPTURED=1',flush=True)
        return fingerprints

    @staticmethod
    def browse_history_tip_close(nodes):
        """Only a uniquely identified privacy tip's close control, never opt in."""
        prefix='com.kwai.video.basis_extension:id/'
        titles=[n for n in nodes if n.get('resource-id')==prefix+'browse_access_tip_dialog_title'
                and ' '.join(n.get('text','').split())=='Histórico de navegação']
        closes=[n for n in nodes if n.get('resource-id')==prefix+'browse_access_tip_dialog_close'
                and n.get('clickable')=='true' and n.get('enabled')=='true'
                and ku.center(n.get('bounds',''))]
        return closes[0] if len(titles)==1 and len(closes)==1 else None

    @staticmethod
    def post_share_node(detail):
        textual=[n for n in detail if n.get('text','').casefold()=='compartilhar' and ku.center(n.get('bounds',''))]
        forward=[n for n in detail if n.get('resource-id')=='com.kwai.video.basis:id/forward_button'
                 and n.get('clickable')=='true' and n.get('enabled')=='true'
                 and ku.center(n.get('bounds',''))]
        return textual[0] if len(textual)==1 else (forward[0] if not textual and len(forward)==1 else None)

    def capture_first_profile_post(self,require_caption):
        """Read exact video title and public share URL from the first profile card."""
        nodes=self.dump('98-profile-before-select')
        if not safe.account_pattern(self.expected_account()).search(ku.text_blob(nodes).casefold()):
            raise ku.KwaiUpError('post-link-account-mismatch')
        thumbs=[n for n in nodes if n.get('resource-id')==ku.PROFILE_THUMB_ID and ku.center(n.get('bounds',''))]
        if not thumbs:raise ku.KwaiUpError('post-link-profile-card-missing')
        thumbs.sort(key=lambda n:ku.bounds_tuple(n.get('bounds','')) or (9999,9999,9999,9999))
        self.tap_node(thumbs[0],2)
        share=None
        wanted=self._caption_key(self.cfg.caption)[:55] if require_caption else ''
        for attempt in range(8):
            detail=self.dump('98-post-detail',screenshot=False)
            close=self.browse_history_tip_close(detail)
            if close is not None:
                self.tap_node(close,1)
                detail=self.dump('98-post-detail-after-privacy-tip',screenshot=False)
                if self.browse_history_tip_close(detail) is not None:
                    raise ku.KwaiUpError('post-link-privacy-tip-still-visible')
            blob=ku.text_blob(detail)
            share=self.post_share_node(detail)
            if share and (not require_caption or (len(wanted)>=25 and wanted in self._caption_key(blob))):
                break
            if attempt==7:
                raise ku.KwaiUpError('post-link-exact-caption-not-visible' if require_caption else 'post-link-share-not-visible')
            time.sleep(2)
        self.tap_node(share,2)
        menu=self.dump('98-post-share-menu',screenshot=False)
        return self.direct_share_receipt(menu)

    @staticmethod
    def direct_share_menu_node(nodes):
        matches=[n for n in nodes
                 if n.get('resource-id')=='com.kwai.video.basis:id/share_to_text'
                 and ' '.join(n.get('text','').split())=='Mais'
                 and n.get('clickable')=='true' and n.get('enabled')=='true'
                 and ku.center(n.get('bounds',''))]
        return matches[0] if len(matches)==1 else None

    @staticmethod
    def share_receiver_node(nodes):
        # Android chooser can render the label as a non-clickable child of the
        # clickable app tile; its exact enabled label bounds are safe to tap.
        matches=[n for n in nodes if ' '.join(n.get('text','').split())=='Anthares Kwai Share Proof'
                 and n.get('enabled')=='true' and ku.center(n.get('bounds',''))]
        return matches[0] if len(matches)==1 else None

    @staticmethod
    def chooser_resumed(activity):
        components=[]
        for line in activity.splitlines():
            if re.search(r'\b(?:mResumedActivity|topResumedActivity|ResumedActivity)\s*[:=]',line):
                matches=re.findall(r'\b([A-Za-z0-9_.]+/[A-Za-z0-9_.$]+)\b',line)
                components.extend(matches)
        return set(components)=={'android/com.android.internal.app.ChooserActivity'}

    @staticmethod
    def fresh_share_receipt(log, started_ms, now_ms):
        receipts=set()
        for line in log.splitlines():
            match=re.search(r'\bDIRECT_SHARE_RECEIPT at_ms=(\d{10,16}) url=(https://k[.]kwai[.]com/p/[A-Za-z0-9_-]+)\s*$',line)
            if not match:continue
            timestamp,url=int(match.group(1)),match.group(2)
            if started_ms<=timestamp<=now_ms+10000:
                receipts.add((timestamp,url))
        if len(receipts)>1:
            raise ku.KwaiUpError('post-link-direct-share-ambiguous')
        return next(iter(receipts))[1] if receipts else None

    def direct_share_receipt(self,menu):
        # The existing device-specific signed receiver is a prerequisite.
        # No browser, clipboard, ToS acceptance, installation, or external app
        # selection is performed here. A missing receiver fails closed.
        path=self.adb.run('shell','pm','path','us.anthares.shareproof',timeout=10)
        if not any(re.fullmatch(r'package:/[^\r\n]+[.]apk',line.strip()) for line in path.splitlines()):
            raise ku.KwaiUpError('post-link-direct-share-receiver-missing')
        more=self.direct_share_menu_node(menu)
        if more is None:
            raise ku.KwaiUpError('post-link-direct-share-menu-missing')
        started_ms=int(time.time()*1000)
        self.tap_node(more,1)
        deadline=time.monotonic()+25
        chooser_selected=False
        while time.monotonic()<deadline:
            log=self.adb.run('logcat','-d','-s','AntharesKwaiShare:I','*:S',timeout=8)
            receipt=self.fresh_share_receipt(log,started_ms,int(time.time()*1000))
            if receipt:return receipt
            if not chooser_selected:
                activity=self.adb.run('shell','dumpsys','activity','activities',timeout=8)
                if self.chooser_resumed(activity):
                    chooser=self.dump('98-post-direct-share-chooser',screenshot=False)
                    target=self.share_receiver_node(chooser)
                    if target is None:
                        raise ku.KwaiUpError('post-link-direct-share-target-not-unique')
                    # Re-confirm the exact resumed chooser immediately before selection.
                    activity=self.adb.run('shell','dumpsys','activity','activities',timeout=8)
                    if not self.chooser_resumed(activity):
                        raise ku.KwaiUpError('post-link-direct-share-chooser-changed')
                    self.tap_node(target,1)
                    chooser_selected=True
            time.sleep(0.5)
        raise ku.KwaiUpError('post-link-direct-share-receipt-missing')


    def verify_after_post(self,before):
        """Post proof is exact caption + different public URL on verified account."""
        proof=self.load_ready()
        baseline=str(proof.get('profile_before_url') or '')
        if not re.fullmatch(r'https?://k[.]kwai[.]com/p/[A-Za-z0-9_-]+',baseline):
            raise ku.KwaiUpError('post-link-baseline-required')
        # Do not restart Kwai while the upload is still finishing.
        time.sleep(25)
        deadline=time.monotonic()+max(90,self.cfg.verify_timeout)
        last_error='not-verified'
        while time.monotonic()<deadline:
            try:
                self.verify_identity(force_stop=False)
                self.after_fingerprints=self.profile_fingerprints('99-queue-profile-proof',cold=False)
                url=self.capture_first_profile_post(require_caption=not self.blank_caption_required())
                if url==baseline:
                    last_error='same-public-url-as-before'
                else:
                    self.public_url=url
                    print('KWAI_NEW_POST_PUBLIC_URL='+url,flush=True)
                    return True,('memu-captionless-new-public-url-needs-source-frame-proof' if self.blank_caption_required() else 'memu-exact-caption-new-public-url')
            except ku.HumanVerification:raise
            except (ku.KwaiUpError,OSError) as exc:
                last_error=ku.safe_token(str(exc),'read-only-public-url-proof-failed')
                print('KWAI_VERIFY_RETRY_SAFE='+last_error,flush=True)
            time.sleep(6)
        return False,'memu-post-not-proven:'+last_error



def main():
    mode = sys.argv[1] if len(sys.argv)>1 else ''
    if mode not in ('prepare', 'commit', 'verify'): return 64
    cfg = ku.Config.from_env(mode)
    path = proof_path(cfg.job_id)
    old = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
    if old.get('publication_attempted') and mode != 'verify':
        print('KWAI_UP_STATE=UNCERTAIN DEDUPE_GUARD=1', flush=True)
        return 90
    pub = QueuePublisher(cfg)
    if mode == 'prepare':
        result = pub.prepare()
        if result: return result
        baseline=getattr(pub,'profile_before_url',None)
        if not baseline:
            raise ku.KwaiUpError('post-link-baseline-capture-required')
        ready=json.loads(pub.ready_file.read_text(encoding='utf-8'))
        ready['profile_before_url']=baseline
        nodes = pub.dump('22-caption-proof')
        field = ku.find_id(nodes, ku.EDITOR_ID) or next((n for n in nodes if n.get('resource-id')==ku.EDITOR_ID), {})
        if pub.blank_caption_required():
            if not pub.caption_editor_blank(nodes):raise ku.KwaiUpError('caption-blank-proof-mismatch')
            ready['caption_optional']=True
            ready['caption_editor_blank_verified']=True
        elif ' '.join(field.get('text','').split()) != ' '.join(cfg.caption[:150].split()):
            raise ku.KwaiUpError('caption-proof-mismatch')
        save_proof(pub.ready_file,ready)
        return 0
    if mode == 'commit':
        # Verify ready/media identity before recording the irreversible attempt.
        pub.load_ready()
        save_proof(path, {'state':'publication_attempted','publication_attempted':True,'job_id':cfg.job_id})
        result = pub.commit()
    else:
        result = pub.verify()
    if result == 0:
        url=str(getattr(pub,'public_url','') or '')
        if not re.fullmatch(r'https://k[.]kwai[.]com/p/[A-Za-z0-9_-]+',url):
            raise ku.KwaiUpError('public-link-required-for-verified-post')
        # This is the same durable proof consumed by queue.evidence().
        # Atomic write happens before marking the job verified.
        save_proof(cfg.artifacts/'public-link-proof.json',{
            'ok':True,'expected_account':pub.expected_account().lstrip('@').lower(),
            'public_url':url,'caption':cfg.caption,'job_id':cfg.job_id,
            'caption_optional':pub.blank_caption_required(),
            'kind':('kwai_exact_account_distinct_url_captionless' if pub.blank_caption_required() else 'kwai_exact_account_caption_distinct_url'),
            'timestamp':int(time.time())})
        save_proof(path, {'state':'verified','publication_attempted':True,'job_id':cfg.job_id,
            'caption':cfg.caption,'caption_optional':pub.blank_caption_required(),
            'verification_evidence':('memu-captionless-new-public-url-needs-source-frame-proof' if pub.blank_caption_required() else 'memu-exact-caption-new-public-url'), 'public_url':getattr(pub,'public_url',None),
            'profile_verification':{'account':pub.expected_account().lstrip('@').lower(),
                'caption':cfg.caption,'post_time':str(int(time.time())),
                'fingerprints':pub.after_fingerprints,
                'screenshot':str(cfg.artifacts/'99-queue-profile-proof.png')}})
    return result


if __name__ == '__main__':
    try: raise SystemExit(main())
    except ku.KwaiUpError as error:
        print('KWAI_UP_STATE=FAILED_SAFE REASON='+ku.safe_token(str(error)), flush=True)
        raise SystemExit(70)
