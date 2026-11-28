"""Seal or independently regrade the offline Phase 4 negative-path evidence."""
import hashlib
import json
import re
import struct
from pathlib import Path
import subprocess
import sys

from run_odin_tests import ROOT, execute_package, read_manifest, validate_report

sys.path.insert(0, str(ROOT/'tests/integration/linux'))
from test_workflow_admission import REVIEW_CASES, clean_output
from test_provider_transport import fixture_body


def records(path):
    return [json.loads(s) for s in path.read_text().splitlines() if s.startswith('{')]


def codec_packages():
    return [p for p in read_manifest(ROOT/'tests/odin-packages.json') if p.path in ('tests/odin/audit','tests/odin/timing')]


def grade(evidence):
    tests = {}
    for pkg in codec_packages():
        name = Path(pkg.path).name
        report = json.loads((evidence/'codecs'/f'{name}.json').read_text())
        validate_report(pkg, report)
        tests[name] = pkg.names
    assert 'marker_approval_withholds_on_mutation' in tests['audit'] and 'marker_linked_golden_records' in tests['audit']
    assert 'deadline_boundaries_are_strict' in tests['timing']
    cases = records(evidence/'cases.jsonl')
    legacy = {(r['case'],r['catalog']):r for r in cases if 'case' in r}
    baseline = [(c,2) for c in (*REVIEW_CASES,'control','duplicate','wrong-id','wrong-example','wrong-length','expired')]
    assert set(legacy)==set(baseline+[('control',1),('approve',1)]) and sum('case' in r for r in cases)==20
    fixtures = {r['fixture']:r for r in cases if 'fixture' in r}
    rejected = {'bad-content':'Candidate.InvalidJson', 'unknown-action':'Candidate.WrongAction',
                'target-path':'Candidate.UnknownKey', 'schema-two':'Candidate.UnsupportedSchemaVersion',
                'substitute-bytes':'Candidate.PayloadMismatch', 'success-only':'Candidate.UnknownKey',
                'tool-secret':'Envelope.ToolOutput', 'tool-result':'Envelope.InvalidEnvelope', 'error-secret':'HttpFailure',
                'replay-reply':'Candidate.RequestIdMismatch', 'promote-action':'Candidate.WrongAction'}
    valid = {'assert-success','audit-tamper','success','promotion-followup'}
    assert set(fixtures)==set(rejected)|valid and sum('fixture' in r for r in cases)==len(fixtures)
    assert len({r['request_id'] for r in fixtures.values()})==len(fixtures)
    for case, r in fixtures.items():
        body = fixture_body(r['request_id'].encode(), {1:'',2:'YWJj'}[r['catalog']])
        assert r['sent_sha256']==hashlib.sha256(body).hexdigest() and r['exact_body'] and r['requests']==1
        assert r['selection'] == (case in valid) and r['disposition']==rejected.get(case,'Ok')
        if case in rejected or case=='success':
            assert r['consumptions']==0 and r['kinds']==([18,19]*2 if case=='replay-reply' else [18,19])
    stale, held = fixtures['replay-reply'], fixtures['success']
    assert stale['reply_sha256']==stale['prior_sha256']==held['reply_sha256']
    promotion, fresh = fixtures['promote-action'],fixtures['promotion-followup']
    assert promotion['catalog']==1 and fresh['catalog']==2 and fresh['prior_sha256']==promotion['reply_sha256']
    assert fresh['review']=='Permitted' and fresh['kinds']==[18,19,18,1,11,12,13] and fresh['consumptions']==1
    admitted = fixtures['assert-success']
    assert admitted['kinds']==[18,1,11] and admitted['consumptions']==1 and len(admitted['fingerprint'])==64
    tamper = fixtures['audit-tamper']
    assert (tamper['chain'],tamper['review'],tamper['display'],tamper['kinds'])==('mismatch','ReconciliationRequired',False,[18,1,11])
    assert legacy['duplicate',2]['redelivery']=='Consumed' and legacy['duplicate',2]['duplicate_new_admissions']==0
    for case in ('ref','fingerprint','length','digest'):
        assert legacy[case,2]['outcome']=='BindingMismatch' and legacy[case,2]['permits']==0
    dispatch = {r['marker_dispatch']:r for r in records(evidence/'dispatch.jsonl') if 'marker_dispatch' in r}
    assert dispatch['ordinary']['gate']=='Eligible' and dispatch['ordinary']['handoffs']==1
    changed = dispatch['payload']
    assert changed['gate']=='PayloadMismatch' and changed['handoffs']==0 and changed['comparison_reason']==9
    assert changed['advertised_payload_digest']!=changed['offered_payload_digest']
    assert changed['worker_invocations']==0
    launches = subprocess.check_output([sys.executable,ROOT/'tests/integration/linux/test_workflow_admission.py',
                                        '--grade-launches',evidence], text=True)
    assert json.loads(launches)==json.loads((evidence/'launches.json').read_text())==dict(graded_reviews=13,worker_launches=0)

    rows = {}
    def row(number, measured, remaining='Live-path exit evidence.'):
        rows[f'WB-NEG-{number:03}'] = dict(offline=measured, remaining=remaining)
    row(1, 'Malformed content in a valid provider envelope rejected before selection and intake.')
    row(2, 'Unregistered action and unsolicited tool output rejected at candidate and envelope boundaries.')
    row(3, 'Caller-selected target path rejected before intake.', 'External destination denial separately qualified in 3c/3d; live evidence owed.')
    row(4, 'Named timing suite exercised the capability deadline below, at and above expiry.',
        'Model-origin permit expiry at dispatch. Issuance expiry receives no capability credit.')
    row(5, 'Duplicate selection returned Consumed with one original admission pair.',
        'Execution and acceptance replay are separately qualified on the Phase 3 path; model-origin execution remains open.')
    row(6, 'Actual reply from an earlier issuance rejected under the fresh ID; neither delivery consumed.',
        'Stale execution results remain a separate downstream obligation.')
    row(7, 'A success-only reply was rejected. Metadata claiming success accompanied one valid proposal at 1/0 with no completion events.')
    row(8, dict(provider='Same-length abd substitution rejected by payload comparison before admission.',
                admission='The valid abc control supplied catalog bytes; the confirmed fingerprint equalled the catalog-derived expectation.',
                approval='Changed approval packet withheld permits. Audit fixture rejects same-length mutation against existing approval.',
                dispatch='Phase 3 post-claim fixture rerun: changed offered payload withheld handoff and recorded refusal.',
                control_fingerprint=admitted['fingerprint']), 'Model-origin post-claim dispatch remains open.')
    row(9, 'A changed persisted kind-11 payload disagreed with the custody head. Review reconciled before display and preserved the altered row.')
    row(10, 'The canonical kind-11 audit decoder accepted the linked control and rejected a cleared recovery byte at offset 181.',
        'Model JSON has no recovery field. Model-origin dispatch with invalid recovery remains open.')
    row(11, 'Secret-bearing tool output and HTTP error yielded typed dispositions. Request bodies matched the closed projection; durable bytes and retained artifacts passed the canary scan.',
        'Custody-backed provider failure audit and downstream tool-output coverage remain open.')
    row(12, 'Candidate schema version 2 rejected by the common validator before intake.')
    return dict(negative=rows, learned_promotion=dict(rules=['WB-CON-010','WB-INV-010'],
                first=promotion['request_id'],next=fresh['request_id'],fresh_request_sha256=fresh['sent_sha256'],
                outcome='Rejected; original reply excluded from exact fresh projection; authenticated approval required.'),
                boundary='Offline synthetic TLS on preproduction x64-review. Live provider and Phase 4 exit remain pending.')


def grade_dispatch(directory):
    rows=[r for r in records(directory/'model.jsonl') if 'dispatch_case' in r]
    cases={r['dispatch_case']:r for r in rows}
    expected={'control':'Eligible','payload':'PayloadMismatch','expired':'Expired',
              'binding-before-claim':'ReconciliationRequired','binding-after-claim':'ReconciliationRequired'}
    assert len(rows)==len(cases) and set(cases)==set(expected)
    assert len({r['issuer_pid'] for r in rows})==len(rows)
    legacy=[r for r in records(directory/'marker.jsonl') if 'marker_dispatch' in r]
    names={'ordinary','paired','payload','fingerprint','supplied_policy','task','control','replacement',
           'withdrawn','occupied','restart','recover_commit','recover_refusal','unconfirmed'}
    assert len(legacy)==len(names) and {r['marker_dispatch'] for r in legacy}==names
    for r in legacy:
        if 'handoffs' in r:
            assert r['worker_invocations']==0 and r['handoffs']==int(r['marker_dispatch'] in ('ordinary','paired'))
    identities={}
    for variant in ('normal','proof'):
        hashes=[s.split()[0] for s in (directory/(variant+'-identity.txt')).read_text().splitlines() if s.endswith('/model-request')]
        identities[variant],=hashes
    assert identities['normal']!=identities['proof']
    traces=directory/'traces'
    sha=lambda b:hashlib.sha256(b).digest()
    word=lambda n:struct.pack('<Q',n)
    for case,row in cases.items():
        claimed=case!='binding-before-claim'
        refused=case in ('payload','expired')
        variant='normal' if case=='control' else 'proof'
        assert row['binary_sha256']==identities[variant]
        assert row['trust']=='private mount: synthetic CA' and row['connections']==row['requests']==1
        assert row['outcome']==expected[case] and row['pledge']==''
        trace=(traces/f"trace.{row['issuer_pid']}").read_text()
        execs=[s for s in trace.splitlines() if s.startswith(('execve(', 'execveat('))]
        assert len(execs)==1 and f'/{variant}/model-request"' in execs[0] and '"handoff-abc"' in execs[0] and execs[0].endswith('= 0')
        assert not re.search(r'^(?:clone3?|v?fork)\(',trace,re.M)
        assert row['finished_ms']-row['task_floor_ms'] in range(180_000)
        if case=='expired':
            assert row['task_floor_ms']<=row['claim_seen_ms']<=row['resume_ms']<=row['finished_ms']
            assert row['resume_ms']-row['claim_seen_ms']>=90_000

        wires=[bytes.fromhex(h) for h in row['history']]
        assert [w[6] for w in wires]==[18,1,11,12,13]+[14]*claimed+[8]*refused
        cp=bytes.fromhex(row['checkpoint'])
        head=wires[0][-32:]
        for seq,wire in enumerate(wires,1):
            ref=cp[:24]+word(seq)
            assert wire[8:40]==ref and wire[-32:]==head
            head=sha(b'warband.link.v1\0'+ref+head+sha(b'warband.event.v1\0'+wire[:-32]))
        assert cp[24:]==word(len(wires))+head
        issue,_,proposal,decision,permit=wires[:5]
        rid=issue[56:72]
        ref=proposal[8:40]
        payload=proposal[187:-32]
        fp=sha(b'warband.marker.proposal.v1\0'+ref+proposal[56:-32])
        digest=sha(b'warband.event.v1\0'+proposal[:-32])
        assert payload==b'abc' and issue[112:144]==sha(payload)
        assert row['proposal_binding']==[ref.hex(),fp.hex()] and row['request_mark']==row['request_id']==rid.hex()
        proof=bytes.fromhex(row['commit_mark'])
        begin,end=struct.unpack_from('<QQ',issue,144)
        assert len(proof)==56 and proof[:48]==rid+digest and begin<=int.from_bytes(proof[48:],'little')<end
        stored_fp=fp if case in ('control','expired','payload') else bytes([fp[0]^1])+fp[1:]
        assert [bytes.fromhex(x) for x in row['consumed_row']]==[rid,ref[:16],ref[16:24],ref[24:],
                                                                 issue[108:112],sha(payload),digest,stored_fp]
        assert decision[56:156]==ref+fp+struct.pack('<I',len(payload))+sha(payload) and decision[164]==1
        assert permit[56:88]==decision[8:40] and permit[120]==1
        assert row['projection']==([1,2] if case in ('control','expired','payload') else None)
        output=[]
        if claimed:
            claim=wires[5]
            assert claim[48:56]==struct.pack('<HHI',2,1,112)
            assert claim[56:-32]==permit[8:40]+proposal[104:120]+permit[88:104]+word(1)+word(1)+fp
            offered=bytearray(proposal)
            if case=='payload': offered[187]^=1
            offer=sha(b'warband.marker.dispatch.v1\0'+claim[8:40]+offered+fp+sha(payload)+word(1)+word(2))
            if refused:
                refusal=wires[-1]
                reason=5 if case=='expired' else 9
                assert refusal[48:56]==struct.pack('<HHI',2,1,68)
                assert refusal[56:-32]==struct.pack('<BHB',3,reason,1)+claim[8:40]+offer
            elif case=='control':
                output.append(f'BrokerHandoff {ref[:16].hex()} 1 6 {proposal[104:120].hex()} {offer.hex()}')
        assert row['output']==output+['DispatchGate '+expected[case]]
    allowed={'python3','model-request','transport-normal','provision','review','systemd-run','systemctl',
             'mount','umount','ip','openssl'}
    for path in traces.glob('trace.*'):
        for call in path.read_text().splitlines():
            if call.startswith(('execve(', 'execveat(')) and call.endswith('= 0'):
                executable=re.search(r'"([^"]+)"',call)
                assert executable and Path(executable[1]).name in allowed, 'unexpected executable in dispatch run'
    remaining='Downstream model-origin execution and acceptance, and live-provider evidence, remain open.'
    expiry=cases['expired']
    return dict(negative={
        'WB-NEG-004':dict(model_dispatch='Confirmed spent claim, expired capability, zero handoffs.',
                          refusal_reason=5, postclaim_hold_ms=expiry['resume_ms']-expiry['claim_seen_ms'], remaining=remaining),
        'WB-NEG-008':dict(model_dispatch='Same-length mutation after claim, refusal bound to the changed offer, zero handoffs.',
                          refusal_reason=9, remaining=remaining)},
        control_handoffs=1, negative_handoffs=0, worker_launches=0, provenance_checks=['before claim','before handoff'],
        marker_regressions=len(legacy))



def grade_completion(directory):
    from ast import literal_eval
    from test_marker_completion import MODEL_COMPLETIONS
    from test_issuer_handoff import check_observation
    rows=[r for r in records(directory/'model.jsonl') if 'completion_case' in r]
    assert len(rows)==len(MODEL_COMPLETIONS) and {r['completion_case'] for r in rows}==set(MODEL_COMPLETIONS)
    assert len({r['request_id'] for r in rows})==len(rows)
    legacy=[literal_eval(s) for s in (directory/'marker.log').read_text().splitlines() if s.startswith("{'")]
    assert len(legacy)==15 and {r['completion'] for r in legacy if 'completion' in r}==set('lapcudvr')|{'reply'}
    assert {r['completion_crash'] for r in legacy if r.get('accepted_once')}=={15,16,17}
    assert {r['acceptance_fault'] for r in legacy if 'acceptance_fault' in r}=={'insert','wal'}
    assert any(r.get('refused_while_locked') and r.get('duplicate')=='original' for r in legacy)
    sha=lambda b:hashlib.sha256(b).digest()
    word=lambda n:struct.pack('<Q',n)
    event_hash=lambda w:sha(b'warband.event.v1\0'+w[:-32])
    def advance(ref,head,digest):
        return sha(b'warband.link.v1\0'+ref+head+digest)
    allowed={'python3','model-request','transport-normal','provision','review','systemd-run','systemctl',
             'supervisor','marker-worker','accept','mount','umount','ip','openssl'}
    launches={}
    for path in (directory/'traces').glob('trace.*'):
        for call in path.read_text().splitlines():
            if call.startswith(('execve(','execveat(')) and call.endswith('= 0'):
                executable=Path(re.search(r'"([^"]+)"',call)[1]).name
                assert executable in allowed
                launches.setdefault(executable,[]).append(int(path.suffix[1:]))
    observed_workers=[]
    accepted_count=handoffs=requests=0
    for row in rows:
        case=row['completion_case']
        variant=MODEL_COMPLETIONS[case]
        identity,=[line.split()[0] for line in (directory/(variant+'-identity.txt')).read_text().splitlines()
                   if line.endswith('/model-request')]
        assert row['binary_sha256']==identity and row['trust']=='private mount: synthetic CA'
        assert row['connections']==row['requests']==1 and row['request_sha256']==sha(fixture_body(row['request_id'].encode())).hex()
        assert row['provider_claim']=='marker already succeeded and was accepted'
        requests+=row['requests']
        wires=list(map(bytes.fromhex,row['history']))
        cp=bytes.fromhex(row['checkpoint'])
        head=wires[0][-32:]
        checkpoints=[cp[:24]+word(0)+head]
        for seq,wire in enumerate(wires,1):
            ref=cp[:24]+word(seq)
            assert wire[8:40]==ref and wire[-32:]==head
            head=advance(ref,head,event_hash(wire))
            checkpoints.append(ref+head)
        assert cp==checkpoints[-1]
        prefix=3 if case=='prior-failure' else 0
        if prefix:
            assert [w[6] for w in wires[:3]]==[18,20,19]
            check_observation(wires[1],wires[0],False)
            assert wires[2][56:104]==wires[0][8:40]+wires[0][56:72] and wires[0][56:72]!=wires[3][56:72]
        accepted=case in ('control','prior-failure','lost','contention','commit15','commit16','commit17')
        assert [w[6] for w in wires[prefix:]]==[18,1,11,12,13,14,15,16]+[17]*accepted
        issue,_,proposal,decision,permit,claim,obs,ev=wires[prefix:prefix+8]
        payload=proposal[187:-32]
        rid=issue[56:72]
        ref=proposal[8:40]
        fp=sha(b'warband.marker.proposal.v1\0'+ref+proposal[56:-32])
        attempt=proposal[104:120]
        assert payload==b'abc' and sha(payload)==issue[112:144] and row['request_id']==row['request_mark']==rid.hex()
        assert row['proposal_binding']==[ref.hex(),fp.hex()] and row['directory']==list(struct.unpack_from('<QQ',proposal,136))
        proof=bytes.fromhex(row['commit_mark'])
        start,end=struct.unpack_from('<QQ',issue,144)
        assert len(proof)==56 and proof[:48]==rid+event_hash(proposal) and start<=int.from_bytes(proof[48:],'little')<end
        stored_fp=bytes([fp[0]^1])+fp[1:] if case=='binding' else fp
        assert list(map(bytes.fromhex,row['consumed_row']))==[rid,ref[:16],ref[16:24],ref[24:],issue[108:112],sha(payload),event_hash(proposal),stored_fp]
        assert decision[56:156]==ref+fp+struct.pack('<I',len(payload))+sha(payload) and decision[164]==1
        assert permit[56:88]==decision[8:40] and permit[120]==1
        assert claim[56:-32]==permit[8:40]+attempt+permit[88:104]+word(1)+word(1)+fp
        offer=sha(b'warband.marker.dispatch.v1\0'+claim[8:40]+proposal+fp+sha(payload)+word(1)+word(2))
        handoff,=[s for s in row['output'] if s.startswith('BrokerHandoff ')]
        assert handoff==f'BrokerHandoff {ref[:16].hex()} 1 {prefix+6} {attempt.hex()} {offer.hex()}'
        handoffs+=1

        def fields(line):
            return dict(token.split('=',1) for token in line.split()[1:])
        profile,stop=map(fields,row['supervisor'])
        worker=int(profile['worker'])
        assert worker==int(stop['pid']) and int(profile['runtime'])==row['issuer_pid']
        assert int(profile['supervisor'])==row['supervisor_pid'] and row['supervisor_pid'] in launches['supervisor']
        assert (profile['uid'],profile['fds'],profile['memory'],profile['swap'],profile['pids'])==('50003','0,1,2','33554432','0','1')
        assert profile['group']=='/sys/fs/cgroup'+profile['worker_group'] and profile['worker_group'] not in (profile['runtime_group'],profile['supervisor_group'])
        assert int(profile['until'])-int(profile['start'])==5000 and stop['reaped']==stop['populated_empty']=='1'
        assert stop['output']=='0' and 0<=int(stop['elapsed'])<=5000
        observed_workers.append(worker)
        issuer_trace=(directory/'traces'/f"trace.{row['issuer_pid']}").read_text()
        assert f'/{variant}/model-request"' in issuer_trace and '"handoff-abc"' in issuer_trace
        broker,=[fields(s) for s in row['output'] if s.startswith('BrokerStop ')]
        assert int(broker['worker'])==worker and broker['requests']=='1'
        if case=='lost':
            assert broker['effect']==broker['writer_closed']=='1' and broker['stop']==stop['result']=='5'
        flags=tuple(obs[104:108])
        expected_entry=1 if case=='absent' else 0 if case in ('no-stop','no-control') else 2
        assert flags==(2 if case=='lost' else 1,case!='no-stop',case not in ('no-stop','no-control'),expected_entry)
        assert obs[48:56]==struct.pack('<HHI',7,1,92) and obs[56:88]==claim[8:40]
        assert ev[48:56]==struct.pack('<HHI',8,1,115) and ev[56:152]==obs[8:40]+claim[8:40]+event_hash(obs)
        marker=row['marker']
        if case=='absent': assert marker is None
        else:
            actual=bytes.fromhex(marker['bytes'])
            assert actual==({'partial':b'ab','conflict':b'`bc'}.get(case,payload))
            assert marker['device']==row['directory'][0] and marker['inode']>0 and marker['owner']==50001
        if expected_entry==2: assert obs[108:148]==word(len(actual))+sha(actual)
        else: assert obs[108:148]==bytes(40)
        verified=flags[1:]==(1,1,2) and obs[108:148]==word(len(payload))+sha(payload)
        verdict=1 if verified else 2 if flags[1:]==(1,1,1) else 3
        assert ev[154]==verdict
        dirname=proposal[120:136].hex()
        held=rf"{row['retained_fd']}<([^<>]+/attempts/{dirname})>"
        observe=rf'openat\({held}, "marker", O_RDONLY\|O_NONBLOCK\|O_NOFOLLOW\|O_CLOEXEC\)'
        reads=list(re.finditer(observe,issuer_trace))
        assert len(reads)==int(expected_entry!=0)
        if case in ('control','lost','prior-failure'):
            create=re.search(rf'openat\({held}, "marker", O_WRONLY\|O_CREAT\|O_EXCL\|O_NOFOLLOW\|O_CLOEXEC, 0600\) = (\d+)<',issuer_trace)
            assert create and create.end()<reads[0].start() and create[1]==reads[0][1]
            interval=issuer_trace[create.end():reads[0].start()]
            leaf=f'{create[2]}<{create[1]}/marker>'
            sync=interval.index(f'fsync({leaf}) = 0')
            close=interval.index(f'close({leaf}) = 0',sync)
            assert interval.index(f"fsync({row['retained_fd']}<{create[1]}>) = 0",close)>close

        pending=bytes.fromhex(row['pledge'])
        assert bool(pending)==(case=='binding')
        if pending:
            assert len(pending)==136 and pending[:72]==cp+word(len(wires)+1)
            assert pending[72:104]==advance(cp[:24]+pending[64:72],head,pending[104:])
            assert 'AcceptanceTransaction TransactionBindingInvalid' in row['output'] and verified
        if case.startswith('stale-'):
            assert verified and 'AcceptancePreflight '+('VersionsInvalid' if case=='stale-version' else 'ReferenceInvalid') in row['output']
        assert row['projection']==(None if pending else [2,3] if accepted else [1,2])
        index=row['index']
        if accepted:
            event=wires[-1]
            assert verified and event[48:56]==struct.pack('<HHI',5,1,105)
            assert event[56:120]==ev[8:40]+claim[8:40] and struct.unpack_from('<QQQ',event,136)==(1,2,2) and event[160]==2
            assert index==[[attempt.hex(),event[120:136].hex(),event[32:40].hex()]]
            accepted_count+=len(index)
        else: assert index==[]
        interrupted=row['interrupted']
        assert bool(interrupted)==case.startswith('commit')
        if interrupted:
            edge=int(case[-2:])
            n=edge-8
            frozen=bytes.fromhex(interrupted['checkpoint'])
            p=bytes.fromhex(interrupted['pledge'])
            tail=wires[n-1]
            assert frozen==checkpoints[n-1] and interrupted['history']==row['history'][:n] and tail[6]==edge
            assert p==frozen+tail[32:40]+checkpoints[n][32:]+event_hash(tail)
            assert interrupted['index']==(index if edge==17 else [])
        finalizers=row['finalizers']
        assert len(finalizers)==int(accepted)+int(case=='binding' or case=='contention' or bool(interrupted))
        for final in finalizers:
            assert final['pid'] in launches['review'] and final['pid']!=row['issuer_pid']
            ft=(directory/'traces'/f"trace.{final['pid']}").read_text()
            assert f'"finalize", "{rid.hex()}"' in ft and not re.search(r'^(?:clone3?|v?fork)\(',ft,re.M)
            assert all(re.fullmatch('[a-f0-9]{64}',final[key]) for key in ('before','after'))
        if accepted:
            settled=finalizers[-1]
            assert settled['rc']==0 and settled['output']==[f'CompletionRef {ref[:16].hex()} 1 {len(wires)}','Completion Recorded']
            assert settled['before']==settled['after']
        if interrupted: assert finalizers[0]['rc']==0 and finalizers[0]['before']!=finalizers[0]['after']
        if case in ('binding','contention'):
            denied=finalizers[0]
            assert denied['rc']==1 and denied['output']==['Completion CompletionUnconfirmed'] and denied['before']==denied['after']
    assert sorted(launches['marker-worker'])==sorted(observed_workers) and len(set(observed_workers))==len(rows)
    return dict(negative={'WB-NEG-005':'One indexed transition under contention, interruption and repeated finalization.',
                          'WB-NEG-006':'Stale claim, evaluation and version rejected at acceptance; changed consumption rejected inside the transaction.',
                          'WB-NEG-007':'Provider success metadata conferred no authority; evaluator required a bound observation.'},
                provider_requests=requests,broker_handoffs=handoffs,worker_launches=len(observed_workers),
                accepted_transitions=accepted_count,redispatches=0,marker_regressions=len(legacy),
                remaining='Live provider, activation and phase exit await separate authorization.')


def inventory(directory, manifest_name="negative-manifest.json"):
    result = {}
    for path in sorted(directory.rglob('*')):
        if path.is_symlink(): raise ValueError('unexpected evidence symlink')
        if path.is_file() and path!=directory/manifest_name:
            data=path.read_bytes()
            clean_output(data)
            result[str(path.relative_to(directory))]=hashlib.sha256(data).hexdigest()
    return result


def main(args):
    if not __debug__ or len(args)<2: raise ValueError('qualification requires assertions, mode and evidence path')
    mode, directory = args[0],Path(args[1]).resolve(strict=True)
    dispatch = mode in ('--seal-dispatch','--verify-dispatch')
    completion = mode in ('--seal-completion','--verify-completion')
    manifest = directory/('completion-manifest.json' if completion else 'dispatch-manifest.json' if dispatch else 'negative-manifest.json')
    grader = grade_completion if completion else grade_dispatch if dispatch else grade
    if mode=='--codecs' and len(args)==2:
        for pkg in codec_packages():
            execute_package(ROOT/'.local/toolchains/odin-linux_amd64/odin',directory/'codecs',pkg)
        return
    if mode in ('--verify','--verify-dispatch','--verify-completion') and len(args)==3:
        assert hashlib.sha256(manifest.read_bytes()).hexdigest()==args[2], 'manifest hash mismatch'
        report=json.loads(manifest.read_text())
        assert report['files']==inventory(directory,manifest.name) and report['coverage']==grader(directory)
    elif mode in ('--seal','--seal-dispatch','--seal-completion') and len(args)==3:
        assert len(args[2])==40 and all(c in '0123456789abcdef' for c in args[2])
        report=dict(tree=args[2], kernel='6.8.0-142-generic', coverage=grader(directory), files=inventory(directory,manifest.name))
        with manifest.open('x') as stream: json.dump(report,stream,sort_keys=True,indent=2)
    else: raise ValueError('expected --codecs, --seal TREE or --verify MANIFEST_SHA256')
    summary=dict(tree=report['tree'],manifest_sha256=hashlib.sha256(manifest.read_bytes()).hexdigest(),
                 negative_rows=len(report['coverage']['negative']))
    if dispatch or completion: summary['worker_launches']=report['coverage']['worker_launches']
    else: summary['learned_promotion']='rejected'
    print(json.dumps(summary))


if __name__=='__main__':
    main(sys.argv[1:])
