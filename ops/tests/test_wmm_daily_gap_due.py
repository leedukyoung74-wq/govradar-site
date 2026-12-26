"""Offline-only regression for daily missed publish guard and fallback caps."""
import datetime as dt
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

ROOT=Path(__file__).resolve().parents[2]
SPEC=importlib.util.spec_from_file_location("wmm_daily_gap_due",ROOT/"ops"/"wmm_daily_gap_due.py")
P=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(P)
NOW=dt.datetime(2026,11,28,9,30,tzinfo=P.KST)

def stamps(when="2026-11-27T10:16:00Z"):
    return {"tenders.json":P.read_utc(when),
            "today.json":P.read_utc(when)}

def run(when,ident,event="workflow_run",conclusion="success"):
    return {"id":ident,"created_at":when,"event":event,
            "status":"completed","conclusion":conclusion}

class DailyMissedOnlyTests(unittest.TestCase):
    def test_kst_date_gate_prevents_second_publish_today(self):
        today=stamps("2026-11-27T22:00:00Z") # KST 28th 07:00
        self.assertEqual(P.decision(today,NOW,"scheduled"),
                         ("TODAY_ALREADY_PUBLISHED",False))
        self.assertEqual(P.decision(today,NOW,"fallback",[],[],100),
                         ("TODAY_ALREADY_PUBLISHED",False))

    def test_previous_day_kst_stamps_due_after_owner_window(self):
        prev=stamps()
        self.assertEqual(P.decision(prev,NOW,"scheduled"),
                         ("SCHEDULED_DAILY_MISSING_FOR_TODAY",True))
        self.assertEqual(P.decision(prev,NOW,"fallback",[],[],101),
                         ("MISSING_TODAY_AND_SAFE_TO_COLLECT",True))
        early=dt.datetime(2026,11,28,0,4,tzinfo=P.KST)
        self.assertEqual(P.decision(prev,early,"fallback",[],[],101),
                         ("DEFER_UNTIL_0005_KST",False))

    def test_new_kst_day_starts_right_after_midnight_once(self):
        last=stamps("2026-12-25T11:41:00Z")  # 25 Dec 20:41 KST
        now=dt.datetime(2026,12,26,0,29,tzinfo=P.KST)
        self.assertEqual(P.decision(last,now,"fallback",[],[],1),
                         ("MISSING_TODAY_AND_SAFE_TO_COLLECT",True))
        done=stamps("2026-12-25T15:34:00Z")  # 26 Dec 00:34 KST
        for later in ((0,40),(8,47),(10,20),(16,59)):
            t=dt.datetime(2026,12,26,*later,tzinfo=P.KST)
            self.assertEqual(P.decision(done,t,"fallback",[],[],1),("TODAY_ALREADY_PUBLISHED",False))
            self.assertEqual(P.decision(done,t,"scheduled",scheduled_slot="auto"),("TODAY_ALREADY_PUBLISHED",False))
        midnight=run("2026-12-25T15:29:30Z",2)  # the midnight attempt still counts toward the two a day
        evening=dt.datetime(2026,12,26,18,47,tzinfo=P.KST)
        self.assertEqual(P.decision(done,evening,"fallback",[],[midnight],1),
                         ("MISSING_PM_SLOT_AND_SAFE_TO_COLLECT",True))
        second=run("2026-12-26T09:47:00Z",3)
        self.assertEqual(P.decision(done,dt.datetime(2026,12,26,23,0,tzinfo=P.KST),"fallback",[],[midnight,second],1),
                         ("DAILY_FALLBACK_ATTEMPT_CAP",False))

    FAST="WMM GOV RADAR fast official data publishing"

    def gate_expression(self):
        """The real `if:` of the due job, evaluated by a tiny translator (no copy of the rule in this test)."""
        wf=(ROOT/".github"/"workflows"/"wmm_daily_gap_recovery.yml").read_text(encoding="utf8")
        body=wf[wf.index("  due:\n"):]
        text=" ".join(body[body.index("if: >-")+6:body.index("    runs-on:")].split())
        lane=wf[wf.index("  group: wmm-daily-gap-recovery-${{")+35:]
        return text,lane[:lane.index("}}")]

    @staticmethod
    def evaluate(text,event_name,run_event="",created="",name="",comment=""):
        """Restricted parser, no eval: strings, integers, the names below, contains(), ! == != && || and parentheses."""
        import re
        values={"github.event_name":event_name,"github.event.workflow_run.name":name,
                "github.event.workflow_run.event":run_event,"github.event.workflow_run.created_at":created,
                "github.event.issue.number":80 if comment else 1,"github.event.issue.pull_request":"",
                "github.event.issue.state":"open","github.event.comment.user.login":"leedukyoung74-wq",
                "github.event.comment.author_association":"OWNER","github.event.comment.body":comment}
        pattern=re.compile(r"\s*(?:(&&|\|\||==|!=|!|\(|\)|,)|'([^']*)'|([0-9]+)|([A-Za-z_][\w.]*))")
        tokens=[]; pos=0; source=text.strip()
        while pos<len(source):
            m=pattern.match(source,pos)
            if m is None: raise ValueError("unsupported syntax")
            op,string,number,word=m.groups(); pos=m.end()
            if op is not None: tokens.append(("op",op))
            elif string is not None: tokens.append(("value",string))
            elif number is not None: tokens.append(("value",int(number)))
            elif word=="contains": tokens.append(("op",word))
            elif word in values: tokens.append(("value",values[word]))
            else: raise ValueError("unsupported name: "+word)

        def take(op):
            if tokens and tokens[0]==("op",op):
                tokens.pop(0); return True
            return False
        def need(op):
            if not take(op): raise ValueError("expected "+op)
        def either():
            result=both()
            while take("||"):
                right=both(); result=result or right
            return result
        def both():
            result=compare()
            while take("&&"):
                right=compare(); result=result and right
            return result
        def compare():
            left=unary()
            if take("=="): return left==unary()
            if take("!="): return left!=unary()
            return left
        def unary():
            if take("!"): return not unary()
            if take("("):
                result=either(); need(")"); return result
            if take("contains"):
                need("("); whole=either(); need(","); part=either(); need(")")
                return part in whole
            if not tokens or tokens[0][0]!="value": raise ValueError("expected a value")
            return tokens.pop(0)[1]

        result=either()
        if tokens: raise ValueError("unsupported trailing syntax")
        return result

    def test_gate_expression_parser_rejects_unsupported_syntax(self):
        for text in ("__import__('os')","len('a')","().__class__","github.event_name.upper()",
                     "github.event.unknown","1 + 1","'a' 'b'","contains('a')","('a'",""):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    self.evaluate(text,"schedule")

    def test_only_the_dispatched_midnight_run_may_start_a_collection(self):
        text,lane=self.gate_expression()
        go=lambda ev,at:bool(self.evaluate(text,"workflow_run",ev,at,self.FAST))
        for at in ("2026-12-23T15:28:39Z","2026-12-24T15:28:21Z","2026-12-25T15:28:16Z"):
            self.assertTrue(go("workflow_dispatch",at),at)
            self.assertEqual(self.evaluate(lane,"workflow_run","workflow_dispatch",at,self.FAST),"live")
        # the real extra cron run of 25 December, and the worst case the cron line allows: 12 in the hour
        for at in ["2026-12-25T15:40:11Z"]+["2026-12-26T15:%02d:05Z"%m for m in range(2,60,5)]:
            for ev in ("schedule","push"):
                self.assertFalse(go(ev,at),(ev,at))
                self.assertEqual(self.evaluate(lane,"workflow_run",ev,at,self.FAST),"not-midnight")
        for hour in [h for h in range(24) if h!=15]:
            self.assertFalse(go("workflow_dispatch","2026-12-26T%02d:28:16Z"%hour),hour)
        # a manual dispatch in the same hour but outside 15:28-15:29 is rejected
        for at in ("2026-12-25T15:05:00Z","2026-12-25T15:27:59Z","2026-12-25T15:30:00Z"):
            self.assertFalse(go("workflow_dispatch",at),at)
            self.assertEqual(self.evaluate(lane,"workflow_run","workflow_dispatch",at,self.FAST),"not-midnight")
        self.assertTrue(go("workflow_dispatch","2026-12-25T15:29:59Z"))
        # the older triggers keep working as before
        self.assertTrue(self.evaluate(text,"schedule"))
        self.assertTrue(self.evaluate(text,"workflow_run","schedule","2026-12-26T03:00:00Z","WMM GOV RADAR hourly public operations watch"))
        self.assertTrue(self.evaluate(text,"issue_comment",comment="/govradar-refresh-daily-if-missed"))
        self.assertFalse(self.evaluate(text,"issue_comment",comment="hello"))

    def replay(self,events,minutes=6,fail=()):
        """One KST day through the real decision(). events: (minute of day, 'primary'|'fallback'). Collections share one lane."""
        base=dt.datetime(2026,12,26,tzinfo=P.KST); at=lambda m:base+dt.timedelta(minutes=m); iso=lambda t:t.astimezone(P.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        written=[at(-200)]; done=[]; prim=[]; back=[]; free=0; out=[]
        for n,(m,kind) in enumerate(sorted(events)):
            now=at(m); seen=max(t for t in written if t<=now); st={k:seen for k in ("tenders.json","today.json")}
            view=lambda L:[dict(r,status="completed" if r["end"]<=m else "in_progress",conclusion=r["conclusion"] if r["end"]<=m else None) for r in L]
            why,due=P.decision(st,now,"scheduled",scheduled_slot="auto") if kind=="primary" else P.decision(st,now,"fallback",view(prim),view(back),-1)
            out.append((m,kind,why))
            if not due: continue
            start=max(m,free); free=start+minutes; ok=n not in fail
            if ok: written.append(at(free))
            done.append((start,kind,ok)); (prim if kind=="primary" else back).append({"id":n,"created_at":iso(now),"event":"schedule" if kind=="primary" else "workflow_run","end":free,"conclusion":"success" if ok else "failure"})
        return done,out

    def test_replay_of_whole_days_has_no_gap_and_a_bounded_number_of_collections(self):
        watch=[(m,"fallback") for m in (315,527,743,1127,1400)]
        real=[(29,"fallback"),(39,"primary")]+watch+[(1086,"primary")]  # 26 December as it really fired, plus the new midnight start
        done,_=self.replay(real)
        self.assertEqual([d[1] for d in done],["fallback","primary"])
        self.assertEqual(done[0][0],29)
        for first in range(0,17*60,3):  # GitHub may start the morning cron at any minute
            for late in (1030,1150,1380):
                done,_=self.replay([(29,"fallback"),(first,"primary"),(late,"primary")]+watch)
                morning=[d for d in done if d[0]<17*60]
                overlap=29<=first<35
                self.assertEqual(len(morning),2 if overlap else 1,(first,morning))
                self.assertLessEqual(sum(d[1]=="fallback" for d in done),2)
                self.assertTrue(any(d[0]>=17*60 for d in done),(first,late,done))
        # cron never fires at all: the midnight start and one evening recovery still fill the day
        done,_=self.replay([(29,"fallback")]+watch)
        self.assertEqual([d[0] for d in done],[29,1127])
        # the midnight collection fails: a later check repairs the morning, and the cap of two holds
        done,_=self.replay([(29,"fallback")]+[(m,"fallback") for m in range(60,1440,15)],fail=(0,))
        self.assertEqual(len(done),2); self.assertTrue(done[1][2]); self.assertGreaterEqual(done[1][0]-done[0][0],180)

    def test_twelve_job_lookups_are_enough_for_the_new_midnight_run(self):
        now=dt.datetime(2026,12,26,14,0,tzinfo=P.UTC)
        shells=[run("2026-12-26T%02d:10:00Z"%h,100+h) for h in range(11)]+[run("2026-12-25T15:29:00Z",99)]
        jobs=lambda ident,token:[{"name":"due","status":"completed","conclusion":"success"},{"name":"refresh","status":"completed","conclusion":"success" if ident==99 else "skipped"}]
        found=P.classify_actual_fallback_attempts(shells,"t",now,None,jobs)
        self.assertEqual([r["id"] for r in found],[99])
        with self.assertRaisesRegex(ValueError,"budget"):  # beyond the limit it stops instead of guessing
            P.classify_actual_fallback_attempts(shells+[run("2026-12-26T12:00:00Z",200)],"t",now,None,jobs)

    def test_pm_slot_refreshes_after_morning_publication_only(self):
        morning=stamps("2026-11-27T22:00:00Z")  # 28 Nov 07:00 KST
        pm=dt.datetime(2026,11,28,18,30,tzinfo=P.KST)
        self.assertEqual(P.decision(morning,pm,"scheduled"),
                         ("TODAY_ALREADY_PUBLISHED",False))
        self.assertEqual(P.decision(morning,pm,"scheduled",scheduled_slot="pm"),
                         ("SCHEDULED_PM_REFRESH_DUE",True))
        afternoon=stamps("2026-11-28T09:30:00Z")  # 28 Nov 18:30 KST
        self.assertEqual(P.decision(afternoon,pm,"scheduled",scheduled_slot="pm"),
                         ("PM_ALREADY_PUBLISHED",False))
        self.assertEqual(P.decision(afternoon,pm,"fallback",[],[],100),
                         ("TODAY_ALREADY_PUBLISHED",False))

    def test_1337_morning_site_publish_does_not_cancel_1710_second_collect(self):
        # The scheduled morning collection may only be published at 13:37.
        # 13:37 is NOT the PM threshold: it must not suppress 17:10.
        published=stamps("2026-11-28T04:37:00Z")  # KST 13:37
        pm=dt.datetime(2026,11,28,17,10,tzinfo=P.KST)
        self.assertEqual(P.decision(published,pm,"scheduled",scheduled_slot="pm"),
                         ("SCHEDULED_PM_REFRESH_DUE",True))
        refreshed=stamps("2026-11-28T08:10:00Z")  # KST 17:10
        self.assertEqual(P.decision(refreshed,dt.datetime(2026,11,28,19,0,tzinfo=P.KST),
                                    "scheduled",scheduled_slot="pm"),
                         ("PM_ALREADY_PUBLISHED",False))

    def test_delayed_am_timer_1851_kst_is_not_silently_skipped(self):
        # This actually happened 2026-12-01: scheduled job 46620779408
        # started 09:51Z and used --slot am, returning TODAY_ALREADY_PUBLISHED.
        # That does not prove the nominal event was the PM timer.
        am_feed=stamps("2026-12-01T03:26:00Z")  # 12:26 KST
        actual=dt.datetime(2026,12,1,18,51,tzinfo=P.KST)
        self.assertEqual(P.decision(am_feed,actual,"scheduled",scheduled_slot="am"),
                         ("TODAY_ALREADY_PUBLISHED",False))
        self.assertEqual(P.decision(am_feed,actual,"scheduled",scheduled_slot="auto"),
                         ("SCHEDULED_PM_REFRESH_DUE",True))
        already_pm=stamps("2026-12-01T08:26:00Z")  # 17:26 KST
        self.assertEqual(P.decision(already_pm,actual,"scheduled",scheduled_slot="auto"),
                         ("PM_ALREADY_PUBLISHED",False))
        before_pm=dt.datetime(2026,12,1,16,59,tzinfo=P.KST)
        self.assertEqual(P.decision(am_feed,before_pm,"scheduled",scheduled_slot="auto"),
                         ("TODAY_ALREADY_PUBLISHED",False))
        at_pm=dt.datetime(2026,12,1,17,0,tzinfo=P.KST)
        self.assertEqual(P.decision(am_feed,at_pm,"scheduled",scheduled_slot="auto"),
                         ("SCHEDULED_PM_REFRESH_DUE",True))

    def test_auto_slot_does_not_bypass_missing_or_future_timestamp(self):
        now=dt.datetime(2026,12,1,20,0,tzinfo=P.KST)
        missing=stamps("2026-12-01T03:26:00Z")
        missing["today.json"]=None
        self.assertEqual(P.decision(missing,now,"scheduled",scheduled_slot="auto")[1],False)
        future=stamps("2026-12-02T14:00:00Z")
        self.assertEqual(P.decision(future,now,"scheduled",scheduled_slot="auto"),
                         ("BLOCKED_PUBLICATION_CLOCK_SKEW",False))

    def test_workflow_schedule_uses_runtime_kst_slot_without_new_cron(self):
        wf=(ROOT/".github"/"workflows"/"schedule.yml").read_text()
        self.assertIn('--slot "auto"',wf)
        self.assertNotIn(r'\\n      - name:',wf)
        self.assertIn('\n      - name: Official scheduled attempt only when current KST collection slot is due\n',wf)
        self.assertNotIn("github.event.schedule == '10 8 * * *' && 'pm' || 'am'",wf)
        self.assertIn('17:10 KST',wf)
        self.assertEqual(wf.count('    - cron:'),3)
        self.assertIn('daily:\n    needs: preflight_daily',wf)
        self.assertIn('secrets.DAPA_KEY',wf)
        self.assertIn('secrets.SAM_KEY',wf)

    def test_pm_slot_never_runs_in_morning_or_with_bad_stamps(self):
        morning=stamps("2026-11-27T22:00:00Z")
        self.assertEqual(P.decision(morning,NOW,"scheduled",scheduled_slot="pm"),
                         ("DEFER_PM_UNTIL_1700_KST",False))
        unknown=dict(morning);unknown["today.json"]=None
        pm=dt.datetime(2026,11,28,18,30,tzinfo=P.KST)
        self.assertFalse(P.decision(unknown,pm,"scheduled",scheduled_slot="pm")[1])

    def test_twice_daily_timer_is_explicit_and_llm_free(self):
        scheduled=(ROOT/".github"/"workflows"/"schedule.yml").read_text()
        self.assertIn('10 21 * * *',scheduled)
        self.assertIn('10 8 * * *',scheduled)
        self.assertIn('--slot',scheduled)
        self.assertIn('feeds.yml@src',scheduled)
        self.assertNotIn('anthropic',scheduled.lower())
        self.assertNotIn('openai_api_key',scheduled.lower())

    def test_missing_and_future_timestamps_block(self):
        bad=stamps()
        bad["tenders.json"]=None
        self.assertEqual(P.decision(bad,NOW,"scheduled")[1],False)
        future=stamps("2026-11-29T10:00:00Z")
        self.assertEqual(P.decision(future,NOW,"fallback",[],[],1)[1],False)

    def test_ongoing_primary_daily_recent_prevents_duplicate(self):
        primary=[run("2026-11-28T00:05:00Z",71,"schedule",None)]
        self.assertEqual(P.decision(stamps(),NOW,"fallback",primary,[],5),
                         ("RECENT_PRIMARY_DAILY_ATTEMPT",False))

    def test_recent_owner_fallback_attempt_suppresses_repeat(self):
        last=[run("2026-11-28T00:15:00Z",3)]
        self.assertEqual(P.decision(stamps(),NOW,"fallback",[],last,4),
                         ("DAILY_FALLBACK_COOLDOWN",False))
        # The current GitHub run itself appears in the API list; exclude it.
        self.assertEqual(P.decision(stamps(),NOW,"fallback",[],last,3),
                         ("MISSING_TODAY_AND_SAFE_TO_COLLECT",True))

    def test_unrelated_skipped_issue_comments_cannot_exhaust_fallback_cap(self):
        # Real repo: after issue #80 progress notes on 2026-12-01, every
        # unrelated comment produces a completed/skipped workflow run.
        # They must not consume scarce fallback attempts or reset cooldown.
        past=stamps()
        eight=[run(f"2026-11-28T00:{n:02d}:00Z",100+n,
                   event="issue_comment",conclusion="skipped") for n in range(8)]
        self.assertEqual(P.decision(past,NOW,"fallback",[],eight,500),
                         ("MISSING_TODAY_AND_SAFE_TO_COLLECT",True))
        primary=run("2026-11-28T00:15:00Z",999,
                    event="issue_comment",conclusion="success")
        self.assertEqual(P.decision(past,NOW,"fallback",[],eight+[primary],500),
                         ("DAILY_FALLBACK_COOLDOWN",False))

    def test_skipped_owner_issue_is_not_a_cooldown_even_when_recent(self):
        only=[run("2026-11-28T00:28:00Z",77,
                  event="issue_comment",conclusion="skipped")]
        self.assertEqual(P.decision(stamps(),NOW,"fallback",[],only,500),
                         ("MISSING_TODAY_AND_SAFE_TO_COLLECT",True))

    def test_attempt_cap_blocks_even_if_retries_are_far_apart(self):
        later=dt.datetime(2026,11,28,17,30,tzinfo=P.KST)
        prior=[run("2026-11-28T00:20:00Z",21),
               run("2026-11-28T04:20:00Z",22)]
        self.assertEqual(P.decision(stamps(),later,"fallback",[],prior,40),
                         ("DAILY_FALLBACK_ATTEMPT_CAP",False))

    def test_missed_pm_slot_after_1830_eligible_with_morning_cache(self):
        morning = stamps("2026-12-01T03:26:00Z")  # 12:26 KST, not PM.
        now = dt.datetime(2026, 12, 1, 19, 1, tzinfo=P.KST)
        self.assertEqual(
            P.decision(morning, now, "fallback", [], [], 400),
            ("MISSING_PM_SLOT_AND_SAFE_TO_COLLECT", True))

    def test_pm_backup_waits_until_1830_and_never_fakes_a_refresh(self):
        morning = stamps("2026-12-01T03:26:00Z")
        now = dt.datetime(2026, 12, 1, 18, 29, tzinfo=P.KST)
        self.assertEqual(
            P.decision(morning, now, "fallback", [], [], 400),
            ("DEFER_PM_FALLBACK_UNTIL_1830_KST", False))
        fresh = stamps("2026-12-01T09:00:00Z")  # 18:00 KST
        self.assertEqual(P.decision(fresh, dt.datetime(
            2026, 12, 1, 19, 0, tzinfo=P.KST), "fallback", [], [], 400),
            ("TODAY_ALREADY_PUBLISHED", False))

    def test_pm_backup_respects_recent_scheduled_3h_cooldown(self):
        morning = stamps("2026-12-01T03:26:00Z")
        now = dt.datetime(2026, 12, 1, 19, 1, tzinfo=P.KST)
        recent = [run("2026-12-01T09:51:53Z", 46620779408, event="schedule")]
        self.assertEqual(P.decision(morning, now, "fallback", recent, [], 400),
                         ("RECENT_PRIMARY_DAILY_ATTEMPT", False))

    def test_active_scheduled_daily_over_three_hours_still_blocks_race(self):
        now=dt.datetime(2026,12,1,22,40,tzinfo=P.KST)
        scheduled=run("2026-12-01T09:00:00Z",205,"schedule",None)
        scheduled["status"]="in_progress"
        self.assertEqual(P.decision(stamps("2026-12-01T03:26:00Z"),
                         now,"fallback",[scheduled],[],400),
                         ("RECENT_PRIMARY_DAILY_ATTEMPT",False))
        complete=dict(scheduled,status="completed",conclusion="success")
        self.assertEqual(P.decision(stamps("2026-12-01T03:26:00Z"),
                         now,"fallback",[complete],[],400),
                         ("MISSING_PM_SLOT_AND_SAFE_TO_COLLECT",True))

    def test_near_future_schedule_clock_does_not_launch_duplicate(self):
        now=dt.datetime(2026,12,1,20,0,tzinfo=P.KST)
        scheduled=run("2026-12-01T11:03:00Z",206,"schedule",None)
        scheduled["status"]="queued"
        self.assertEqual(P.decision(stamps("2026-12-01T03:26:00Z"),
                         now,"fallback",[scheduled],[],400),
                         ("RECENT_PRIMARY_DAILY_ATTEMPT",False))

    def test_completed_scheduled_shell_without_publication_releases_after_grace(self):
        morning=stamps("2026-12-01T03:26:00Z")
        scheduled=[run("2026-12-01T09:51:53Z", 46620779408, "schedule", "success")]
        now=dt.datetime(2026,12,1,20,10,tzinfo=P.KST)
        self.assertEqual(P.decision(morning,now,"fallback",scheduled,[],250),
                         ("MISSING_PM_SLOT_AND_SAFE_TO_COLLECT",True))

    def test_completed_primary_shell_waits_20_minutes_even_if_no_new_data(self):
        morning=stamps("2026-12-01T03:26:00Z")
        scheduled=[run("2026-12-01T09:51:53Z", 46620779408, "schedule", "success")]
        now=dt.datetime(2026,12,1,19,0,tzinfo=P.KST)
        self.assertEqual(P.decision(morning,now,"fallback",scheduled,[],250),
                         ("RECENT_PRIMARY_DAILY_ATTEMPT",False))

    def test_unknown_or_still_running_primary_never_bypasses_cooldown(self):
        morning=stamps("2026-12-01T03:26:00Z")
        now=dt.datetime(2026,12,1,20,10,tzinfo=P.KST)
        unknown=run("2026-12-01T09:51:53Z",300,"schedule",None)
        active=run("2026-12-01T09:51:53Z",301,"schedule","success")
        active["status"]="in_progress"
        for attempted in (unknown,active):
            with self.subTest(attempt=attempted["id"]):
                self.assertEqual(
                    P.decision(morning,now,"fallback",[attempted],[],250),
                    ("RECENT_PRIMARY_DAILY_ATTEMPT",False))

    def test_partial_manifest_update_cannot_fake_primary_publish_success(self):
        morning=stamps("2026-12-01T03:26:00Z")
        morning["tenders.json"]=P.read_utc("2026-12-01T10:05:00Z")
        scheduled=[run("2026-12-01T09:51:53Z",400,"schedule","success")]
        now=dt.datetime(2026,12,1,20,10,tzinfo=P.KST)
        self.assertEqual(P.decision(morning,now,"fallback",scheduled,[],250),
                         ("MISSING_PM_SLOT_AND_SAFE_TO_COLLECT",True))

    def test_pm_backup_respects_two_attempt_cap_and_owner_noise(self):
        morning = stamps("2026-12-01T03:26:00Z")
        now = dt.datetime(2026, 12, 1, 23, 30, tzinfo=P.KST)
        prior = [run("2026-12-01T00:01:00Z", 30), run("2026-12-01T06:01:00Z", 31)]
        noise = [run("2026-12-01T13:20:00Z", 45, event="issue_comment",
                     conclusion="skipped")]
        self.assertEqual(P.decision(morning, now, "fallback", [], prior + noise, 401),
                         ("DAILY_FALLBACK_ATTEMPT_CAP", False))
        self.assertEqual(P.decision(morning, now, "fallback", [], noise, 401),
                         ("MISSING_PM_SLOT_AND_SAFE_TO_COLLECT", True))

    def test_owner_noise_does_not_hide_fallback_attempts_beyond_first_page(self):
        now=dt.datetime(2026,12,1,22,0,tzinfo=P.KST)
        # Mimic 150 skipped issue-comment run shells emitted by ordinary notes.
        noise=[run("2026-12-01T11:00:00Z",n,
                   event="issue_comment",conclusion="skipped") for n in range(150)]
        real=[run("2026-12-01T00:20:00Z",900,event="workflow_run"),
              run("2026-12-01T04:20:00Z",901,event="workflow_run"),
              run("2026-11-30T21:00:00Z",902,event="workflow_run")]
        batches=[noise[0:50],noise[50:100],noise[100:150],real]
        class Reply:
            status=200
            def __init__(self,value):self.value=json.dumps({"workflow_runs":value}).encode()
            def __enter__(self):return self
            def __exit__(self,*unused):return False
            def read(self,cap):return self.value[:cap]
        seen=[]
        def source(req,timeout=12):
            from urllib.parse import parse_qs,urlsplit
            page=int(parse_qs(urlsplit(req.full_url).query)["page"][0])
            seen.append(page)
            return Reply(batches[page-1])
        with mock.patch.object(P.urllib.request,"urlopen",side_effect=source):
            got=P.get_runs("wmm_daily_gap_recovery.yml","TEST",now=now)
        self.assertEqual(len(got),153)
        self.assertEqual(seen,[1,2,3,4])
        morning=stamps("2026-12-01T03:26:00Z")
        self.assertEqual(P.decision(morning,now,"fallback",[],got,800),
                         ("DAILY_FALLBACK_ATTEMPT_CAP",False))

    def test_noise_saturating_metadata_budget_fails_closed(self):
        now=dt.datetime(2026,12,1,22,0,tzinfo=P.KST)
        class Reply:
            status=200
            def __init__(self):
                self.value=json.dumps({"workflow_runs":[run(
                    "2026-12-01T11:00:00Z",i,
                    event="issue_comment",conclusion="skipped")
                    for i in range(50)]}).encode()
            def __enter__(self):return self
            def __exit__(self,*unused):return False
            def read(self,cap):return self.value[:cap]
        with mock.patch.object(P.urllib.request,"urlopen",return_value=Reply()) as call:
            with self.assertRaisesRegex(ValueError,"recent_run_history_saturated"):
                P.get_runs("wmm_daily_gap_recovery.yml","TEST",now=now)
            self.assertEqual(call.call_count,P.MAX_RUN_PAGES)

    def test_filtered_recovery_history_bypasses_250_skipped_comment_shells(self):
        now=dt.datetime(2026,12,1,22,10,tzinfo=P.KST)
        relevant=[
            run("2026-12-01T10:10:00Z",802,event="issue_comment"),
            run("2026-12-01T09:10:00Z",801,event="workflow_run"),
        ]
        seen=[]
        class Reply:
            status=200
            def __init__(self, rows):
                self.value=json.dumps({"workflow_runs":rows}).encode()
            def __enter__(self):return self
            def __exit__(self,*args):return False
            def read(self, limit):return self.value[:limit]
        def source(req,timeout=12):
            from urllib.parse import urlsplit,parse_qs
            opts=parse_qs(urlsplit(req.full_url).query)
            status=opts["status"][0]
            page=int(opts["page"][0])
            seen.append((status,page))
            self.assertEqual(page,1)
            self.assertNotEqual(status,"skipped")
            return Reply(relevant if status=="success" else [])
        with mock.patch.object(P.urllib.request,"urlopen",side_effect=source):
            chosen=P.get_non_skipped_recovery_runs("TEST",now=now)
        self.assertEqual({r["id"] for r in chosen},{801,802})
        self.assertEqual(len(seen),len(P.REAL_RECOVERY_STATUSES))
        checked=P.classify_actual_fallback_attempts(
            chosen,"TEST",now,999,
            lambda rid,token:[{"name":"refresh","status":"completed",
                               "conclusion":"skipped"}])
        self.assertEqual(checked,[])
        self.assertEqual(P.decision(
            stamps("2026-12-01T03:26:00Z"),now,"fallback",[],checked,999),
            ("MISSING_PM_SLOT_AND_SAFE_TO_COLLECT",True))

    def test_filtered_recovery_history_counts_manual_and_failed_real_attempts(self):
        now=dt.datetime(2026,12,1,22,10,tzinfo=P.KST)
        completed=run("2026-12-01T08:50:00Z",811,event="workflow_dispatch")
        failed=run("2026-12-01T10:50:00Z",812,event="issue_comment",conclusion="failure")
        class Reply:
            status=200
            def __init__(self,rows):self.value=json.dumps({"workflow_runs":rows}).encode()
            def __enter__(self):return self
            def __exit__(self,*args):return False
            def read(self,cap):return self.value[:cap]
        def source(req,timeout=12):
            from urllib.parse import urlsplit,parse_qs
            status=parse_qs(urlsplit(req.full_url).query)["status"][0]
            if status=="success":return Reply([completed])
            if status=="failure":return Reply([failed])
            return Reply([])
        with mock.patch.object(P.urllib.request,"urlopen",side_effect=source):
            got=P.get_non_skipped_recovery_runs("TEST",now=now)
        self.assertEqual([r["id"] for r in got],[812,811])
        verified=P.classify_actual_fallback_attempts(got,"TEST",now,999,
             lambda rid,token:[{"name":"refresh","status":"completed",
                                 "conclusion":"failure" if rid==812 else "success"}])
        self.assertEqual(P.decision(
            stamps("2026-12-01T03:26:00Z"),now,"fallback",[],verified,999),
            ("DAILY_FALLBACK_ATTEMPT_CAP",False))

    def test_filtered_api_ignoring_status_or_noisy_shell_fails_closed(self):
        now=dt.datetime(2026,12,1,22,10,tzinfo=P.KST)
        class Reply:
            status=200
            def __enter__(self):return self
            def __exit__(self,*args):return False
            def read(self,cap):
                return json.dumps({"workflow_runs":[run(
                    "2026-12-01T10:10:00Z",900,event="issue_comment",
                    conclusion="skipped")]}).encode()
        with mock.patch.object(P.urllib.request,"urlopen",return_value=Reply()):
            with self.assertRaisesRegex(
                    ValueError,"filtered_recovery_returned_skipped_shell"):
                P.get_non_skipped_recovery_runs("TEST",now=now)

    def test_filtered_success_history_still_fails_closed_when_it_saturates(self):
        now=dt.datetime(2026,12,1,22,10,tzinfo=P.KST)
        class Reply:
            status=200
            def __init__(self,rows):self.value=json.dumps({"workflow_runs":rows}).encode()
            def __enter__(self):return self
            def __exit__(self,*args):return False
            def read(self,cap):return self.value[:cap]
        seen=[]
        def source(req,timeout=12):
            from urllib.parse import urlsplit,parse_qs
            query=parse_qs(urlsplit(req.full_url).query)
            seen.append((query["status"][0],int(query["page"][0])))
            rows=[run("2026-12-01T11:00:00Z",
                      int(query["page"][0])*1000+i,event="workflow_run")
                  for i in range(P.RUNS_PER_PAGE)]
            return Reply(rows)
        with mock.patch.object(P.urllib.request,"urlopen",side_effect=source):
            with self.assertRaisesRegex(ValueError,"recent_run_history_saturated"):
                P.get_non_skipped_recovery_runs("TEST",now=now)
        self.assertEqual(seen,[("success",i) for i in range(1,P.MAX_RUN_PAGES+1)])

    def test_noop_due_success_does_not_consume_real_refresh_attempts(self):
        now=dt.datetime(2026,12,1,19,40,tzinfo=P.KST)
        morning=stamps("2026-12-01T03:26:00Z")
        shells=[
            run("2026-12-01T09:00:00Z",601,event="issue_comment"),
            run("2026-12-01T09:10:00Z",602,event="workflow_run"),
        ]
        accessed=[]
        def jobs(ident,token):
            accessed.append(ident)
            return [{"name":"due","status":"completed","conclusion":"success"},
                    {"name":"refresh","status":"completed","conclusion":"skipped"}]
        verified=P.classify_actual_fallback_attempts(shells,"TEST",now,999,jobs)
        self.assertEqual(verified,[])
        self.assertEqual(accessed,[601,602])
        self.assertEqual(P.decision(morning,now,"fallback",[],verified,999),
                         ("MISSING_PM_SLOT_AND_SAFE_TO_COLLECT",True))

    def test_only_actual_refresh_respects_two_attempt_cap(self):
        now=dt.datetime(2026,12,1,22,10,tzinfo=P.KST)
        morning=stamps("2026-12-01T03:26:00Z")
        attempts=[run("2026-12-01T08:40:00Z",701),
                  run("2026-12-01T10:40:00Z",702),
                  run("2026-12-01T12:40:00Z",703)]
        def jobs(ident,token):
            return [{"name":"refresh","status":"completed",
                     "conclusion":"skipped" if ident==702 else "success"}]
        verified=P.classify_actual_fallback_attempts(attempts,"TEST",now,999,jobs)
        self.assertEqual([r["id"] for r in verified],[701,703])
        self.assertEqual(P.decision(morning,now,"fallback",[],verified,999),
                         ("DAILY_FALLBACK_ATTEMPT_CAP",False))

    def test_independent_scheduled_fallback_counts_both_real_attempts(self):
        now=dt.datetime(2026,12,1,22,10,tzinfo=P.KST)
        shells=[run("2026-12-01T00:00:00Z",812,event="schedule"),
                run("2026-12-01T09:47:00Z",813,event="schedule")]
        def jobs(run_id, token):
            return [{"name":"due","status":"completed","conclusion":"success"},
                    {"name":"refresh","status":"completed","conclusion":"success"}]
        good=P.classify_actual_fallback_attempts(
            shells,"TEST",now,999,jobs)
        self.assertEqual([x["id"] for x in good],[812,813])
        self.assertEqual(P.decision(
            stamps("2026-12-01T03:26:00Z"),now,"fallback",[],good,999),
            ("DAILY_FALLBACK_ATTEMPT_CAP",False))

    def test_scheduled_backup_due_without_refresh_does_not_use_attempt(self):
        now=dt.datetime(2026,12,1,22,10,tzinfo=P.KST)
        candidate=run("2026-12-01T09:47:00Z",814,event="schedule")
        def jobs(run_id,token):
            return [{"name":"due","status":"completed","conclusion":"success"},
                    {"name":"refresh","status":"completed","conclusion":"skipped"}]
        effective=P.classify_actual_fallback_attempts(
            [candidate],"TEST",now,999,jobs)
        self.assertEqual(effective,[])
        self.assertEqual(P.decision(
            stamps("2026-12-01T03:26:00Z"),now,"fallback",[],effective,999),
            ("MISSING_PM_SLOT_AND_SAFE_TO_COLLECT",True))

    def test_independent_scheduled_backup_in_progress_blocks_race(self):
        now=dt.datetime(2026,12,1,22,10,tzinfo=P.KST)
        active=run("2026-12-01T12:40:00Z",815,event="schedule")
        active["status"]="in_progress";active["conclusion"]=None
        out=P.classify_actual_fallback_attempts(
            [active],"TEST",now,999,
            lambda *a:self.fail("Active run must not read completed jobs"))
        self.assertEqual([x["id"] for x in out],[815])
        self.assertEqual(P.decision(
            stamps("2026-12-01T03:26:00Z"),now,"fallback",[],out,999),
            ("DAILY_FALLBACK_COOLDOWN",False))

    def test_manual_publish_dispatch_attempt_counts_toward_cap(self):
        now=dt.datetime(2026,12,1,22,10,tzinfo=P.KST)
        earlier=run("2026-12-01T08:40:00Z",710,event="workflow_dispatch")
        later=run("2026-12-01T10:40:00Z",711,event="workflow_run")
        def jobs(ident,token):
            return [{"name":"refresh","status":"completed","conclusion":"success"}]
        verified=P.classify_actual_fallback_attempts(
            [earlier,later],"TEST",now,999,jobs)
        self.assertEqual([z["id"] for z in verified],[710,711])
        self.assertEqual(P.decision(
            stamps("2026-12-01T03:26:00Z"),now,"fallback",[],verified,999),
            ("DAILY_FALLBACK_ATTEMPT_CAP",False))

    def test_unrelated_issue_comments_do_not_queue_live_recovery(self):
        workflow=(ROOT/".github"/"workflows"/"wmm_daily_gap_recovery.yml").read_text(encoding="utf8")
        self.assertIn("wmm-daily-gap-recovery-",workflow)
        self.assertIn("'comment-noise' || 'live'",workflow)
        self.assertIn("github.event.issue.number != 80",workflow)
        self.assertIn("github.event.comment.body != '/govradar-refresh-daily-if-missed'",workflow)
        self.assertIn("github.event.comment.user.login != 'leedukyoung74-wq'",workflow)
        self.assertIn("cancel-in-progress: false",workflow)

    def test_independent_kst_fallback_crons_use_non_hour_boundary(self):
        source=(ROOT/".github"/"workflows"/"wmm_daily_gap_recovery.yml").read_text(encoding="utf8")
        self.assertIn("schedule:",source)
        self.assertIn("cron: '47 23 * * *'",source)
        self.assertIn("cron: '47 9 * * *'",source)
        self.assertIn("github.event_name == 'schedule' ||",source)
        self.assertIn("needs.due.outputs.due == 'true'",source)
        self.assertIn("cancel-in-progress: false",source)

    def test_independent_cron_does_not_bypass_morning_or_pm_gate(self):
        now=dt.datetime(2026,12,1,8,47,tzinfo=P.KST)
        today=stamps("2026-11-30T23:30:00Z")
        self.assertEqual(P.decision(today,now,"fallback",[],[],999),
                         ("TODAY_ALREADY_PUBLISHED",False))
        pm=dt.datetime(2026,12,1,18,47,tzinfo=P.KST)
        pm_missing=stamps("2026-12-01T03:26:00Z")
        self.assertEqual(P.decision(pm_missing,pm,"fallback",[],[],999),
                         ("MISSING_PM_SLOT_AND_SAFE_TO_COLLECT",True))
        pm_fresh=stamps("2026-12-01T09:10:00Z")
        self.assertEqual(P.decision(pm_fresh,pm,"fallback",[],[],999),
                         ("TODAY_ALREADY_PUBLISHED",False))

    def test_manual_default_off_workflow_prevents_refresher(self):
        source=(ROOT/".github"/"workflows"/"wmm_daily_gap_recovery.yml").read_text(encoding="utf8")
        self.assertIn("workflow_dispatch:",source)
        self.assertIn("default: false",source)
        self.assertIn("github.event_name == 'workflow_dispatch' ||",source)
        self.assertIn("(github.event_name != 'workflow_dispatch' || inputs.publish == true)",source)
        self.assertIn("needs.due.outputs.due == 'true'",source)
        self.assertIn("cancel-in-progress: false",source)

    def test_active_unfinished_refresh_reserves_cooldown_slot(self):
        now=dt.datetime(2026,12,1,22,10,tzinfo=P.KST)
        in_progress=run("2026-12-01T12:20:00Z",800)
        in_progress["status"]="in_progress"
        in_progress["conclusion"]=None
        def forbidden_jobs(*args):
            self.fail("No job GET is needed while a workflow is active")
        got=P.classify_actual_fallback_attempts(
            [in_progress],"TEST",now,999,forbidden_jobs)
        self.assertEqual([r["id"] for r in got],[800])
        self.assertEqual(P.decision(
            stamps("2026-12-01T03:26:00Z"),now,"fallback",[],got,999),
            ("DAILY_FALLBACK_COOLDOWN",False))

    def test_incomplete_refresh_job_proof_fails_closed(self):
        now=dt.datetime(2026,12,1,22,10,tzinfo=P.KST)
        runlist=[run("2026-12-01T10:40:00Z",900)]
        with self.assertRaisesRegex(ValueError,"fallback_refresh_job_missing"):
            P.classify_actual_fallback_attempts(
                runlist,"TEST",now,999,lambda i,t:
                [{"name":"due","status":"completed","conclusion":"success"}])
        with self.assertRaisesRegex(ValueError,"fallback_refresh_job_unverified"):
            P.classify_actual_fallback_attempts(
                runlist,"TEST",now,999,lambda i,t:
                [{"name":"refresh","status":"in_progress","conclusion":None}])

    def test_fallback_jobs_reader_rejects_incomplete_pagination(self):
        class Reply:
            status=200
            def __enter__(self):return self
            def __exit__(self,*args):return False
            def read(self,limit):
                return json.dumps({"total_count":51,"jobs":[
                    {"name":"refresh","status":"completed","conclusion":"success"}
                ]}).encode()
        with mock.patch.object(P.urllib.request,"urlopen",return_value=Reply()):
            with self.assertRaisesRegex(ValueError,"fallback_jobs_incomplete"):
                P.read_fallback_jobs(900,"TEST")

    def test_metadata_history_saturation_is_reported_as_hard_block(self):
        code=(ROOT/"ops"/"wmm_daily_gap_due.py").read_text(encoding="utf-8")
        self.assertIn("BLOCKED_GITHUB_HISTORY_SATURATED",code)
        self.assertIn('if reason.startswith("BLOCKED_"):',code)
        self.assertIn("return 2",code)
        self.assertIn("::error title=WMM feed due-check blocked::",code)

    def test_main_offline_preflight_uses_fallback_not_scheduled_am(self):
        script = (ROOT/"ops"/"wmm_daily_gap_due.py").read_text(encoding="utf-8")
        self.assertIn("preliminary, eligible = decision(", script)
        self.assertIn('stamps, now, "fallback", [], []', script)
        self.assertIn("PM_FALLBACK_START = dt.time(18, 30)", script)
        self.assertNotIn('preliminary, _ = decision(stamps, now, "scheduled")', script)

    def test_different_day_recovery_does_not_block(self):
        older=[run("2026-11-27T01:15:00Z",10)]
        self.assertEqual(P.decision(stamps(),NOW,"fallback",[],older,20)[1],True)

    def test_github_metadata_failure_is_not_unlimited_retry(self):
        self.assertEqual(P.decision(stamps(),NOW,"fallback",None,None,1),
                         ("BLOCKED_GITHUB_METADATA_MISSING",False))

    def test_readonly_feed_state_on_disk(self):
        with tempfile.TemporaryDirectory() as folder:
            feeds=Path(folder)/"feeds";feeds.mkdir()
            for name in ("tenders.json","today.json"):
                (feeds/name).write_text(json.dumps({"updated":"2026-11-27T10:16Z"}),
                                        encoding="utf-8")
            before={x.name:x.read_bytes() for x in feeds.iterdir()}
            values=P.read_feed_times(folder)
            self.assertEqual(P.decision(values,NOW,"scheduled")[1],True)
            self.assertEqual(before,{x.name:x.read_bytes() for x in feeds.iterdir()})

    def test_source_code_scope_and_bounded_backup_schedule(self):
        wf=(ROOT/".github"/"workflows"/"wmm_daily_gap_recovery.yml").read_text()
        scheduled=(ROOT/".github"/"workflows"/"schedule.yml").read_text()
        self.assertIn("WMM GOV RADAR hourly public operations watch",wf)
        self.assertIn("github.event.comment.author_association == 'OWNER'",wf)
        self.assertIn("ops/wmm_daily_gap_due.py --mode fallback",wf)
        self.assertIn("ops/wmm_daily_gap_due.py --mode scheduled",scheduled)
        self.assertIn("  schedule:",wf)
        self.assertEqual(wf.count("    - cron:"),2)
        self.assertIn("github.event_name == 'schedule' ||",wf)
        self.assertIn("secrets.DAPA_KEY",wf)
        self.assertIn("secrets.SAM_KEY",wf)
        self.assertIn("dry_run: false",wf)
        self.assertIn("dry_run:",scheduled)
        self.assertIn("10 21 * * *",scheduled)

if __name__ == "__main__":
    unittest.main()
