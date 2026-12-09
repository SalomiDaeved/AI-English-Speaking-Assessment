import { useEffect, useState } from 'react';
import { useLocation, useNavigate, useParams, Link } from 'react-router-dom';
import { ArrowLeft, ArrowRight, AudioLines, CheckCircle2, Download, FileAudio2, Info, Lightbulb, RefreshCcw, ShieldAlert, Sparkles, Trash2, TriangleAlert, Video, Waves } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { api, downloadJSON, downloadResearchRecording, fmtDate, fmtDetailScore } from '../lib/api';
import { Loading, MetricRow, Notice, PageHead, ScoreRing, SectionTitle, StatusPill } from '../components/UI';

function ScoreBox({ label, score, description, color }) {return <div className="result-score-box"><ScoreRing label={label} score={score} description={description} color={color}/></div>;}
function DataUnavailable({ children }) {return <div className="missing-data"><Info size={18}/><span>{children}</span></div>;}
export default function Report() {
  const { id } = useParams();
  const location=useLocation();
  const navigate=useNavigate();
  const { token, user }=useAuth();
  const [report,setReport] = useState(location.state?.newReport?.id===id?location.state.newReport:null);
  const [busy,setBusy] = useState(!report);
  const [error,setError] = useState('');
  const [deleting,setDeleting] = useState(false);
  useEffect(()=>{let active=true;api(`/api/v1/reports/${encodeURIComponent(id)}`,{token}).then(r=>{if(active)setReport(r);}).catch(e=>{if(active)setError(e.message);}).finally(()=>{if(active)setBusy(false);});return()=>{active=false;};},[id,token]);
  async function remove(){if(!confirm('Permanently delete this report and its retained recording, if any?'))return;setDeleting(true);try{await api(`/api/v1/reports/${encodeURIComponent(id)}`,{token,method:'DELETE'});navigate('/history');}catch(err){setError(err.message);setDeleting(false);}}
  async function downloadRecording() {
    try {
      const extension = report.filename.split('.').pop();
      await downloadResearchRecording(id, `${id}.${extension}`, token);
    } catch (err) {
      setError(err.message);
    }
  }
  if(busy&&!report)return <Loading text="Loading your analysis report…"/>;
  if(!report)return <><PageHead title="Report unavailable" subtitle={error||'We could not find this report.'}/><Link to="/history" className="button secondary"><ArrowLeft size={18}/> Back to history</Link></>;
  const d=report.data||{};
  const audio=d.audio||{};
  const rhythm=d.rhythm||{};
  const gaze=d.gaze||{};
  const conf=d.confidence||{};
  const grammar=d.grammar||{};
  const pron=d.pronunciation||{};
  const ps=pron.scores||{};
  const skills=d.speaking_skills||{};
  const feedback=d.feedback||{};
  const scores = conf.subscores || {};
  const hasErrors=(report.errors||[]).length>0;
  return <>
    <div className="back-row"><Link to="/history" className="text-link"><ArrowLeft size={17}/> Back to history</Link></div>
    <PageHead eyebrow="ANALYSIS REPORT" title={user?.role === 'admin' ? "Speaking analysis" : "Your speaking insights"} subtitle={`${report.filename} · ${fmtDate(report.created_at)}`} action={<div className="report-actions"><button className="button secondary" onClick={()=>downloadJSON(report,`speaking-report-${id}.json`)}><Download size={17}/> Export JSON</button><button className="button danger-ghost" disabled={deleting} onClick={remove}><Trash2 size={17}/> Delete</button></div>}/>
    {error&&<Notice tone="warning">{error}</Notice>}
    {report.research_recording && <Notice>Encrypted study recording retained. {user?.role==='admin' && <button type="button" className="button secondary" onClick={downloadRecording}>Download for review</button>}</Notice>}
    <div className="report-banner"><div><StatusPill status={report.status}/><span>{report.media_type==='video'?<Video size={18}/>:<AudioLines size={18}/>} {report.media_type==='video'?'Video + audio recording':'Audio-only recording'}</span></div><span>Research estimates · Not a clinical or certified score</span></div>
    {report.status==='partial'&&<Notice tone="warning">This is a partial analysis. Some modules were unavailable or the recording did not contain the required modality. Available results are shown below; no missing scores have been invented.</Notice>}
    <div className="report-score-grid"><ScoreBox label="Confidence estimate" score={conf.score} color="#166f71" description={conf.calibrated ? "Study-calibrated weights" : "Default research weights"}/><ScoreBox label="Speaking skills" score={skills.score} color="#6057bd" description={skills.complete?'Grammar and pronunciation':'Incomplete language inputs'}/></div>
    <div className="report-detail-grid"><section className="panel"><SectionTitle title="Audio patterns" subtitle="Speech features estimated from transcription"/>
      {d.audio?<div className="metric-grid"><div className="small-metric"><span>Estimated speaking time</span><strong>{fmtDetailScore(audio.speech_word_span_seconds)}s</strong></div><div className="small-metric"><span>Words</span><strong>{audio.word_count??'—'}</strong></div><div className="small-metric"><span>Speech rate</span><strong>{fmtDetailScore(audio.words_per_minute)} <small>WPM</small></strong></div><div className="small-metric"><span>Filler words</span><strong>{audio.filler_count??'—'}</strong></div><div className="small-metric"><span>Silent pauses</span><strong>{audio.pause_count??'—'}</strong></div><div className="small-metric"><span>Pause rate</span><strong>{fmtDetailScore(audio.pause_rate_per_minute)} <small>/min</small></strong></div></div>:<DataUnavailable>Audio feature extraction did not complete.</DataUnavailable>}
    </section>
    <section className="panel"><SectionTitle title="Confidence breakdown" subtitle="Component contributions in the weighted estimate"/>
      {d.confidence?<><MetricRow label="Audio behaviour baseline" value={conf.audio_baseline_score}/><MetricRow label="Filler-word frequency" value={scores.filler}/><MetricRow label="Pause frequency" value={scores.pause}/><MetricRow label="Speaking duration" value={scores.duration}/><MetricRow label="Speech rhythm proxy" value={scores.rhythm_proxy ?? rhythm.score} color="#df8b43"/><MetricRow label="Eye-gaze proxy" value={scores.eye_gaze_proxy}/>{!conf.complete_multimodal&&<p className="subtle-note">Eye-gaze data missing; remaining available weights were renormalized.</p>}</>:<DataUnavailable>Confidence fusion could not run because one or more inputs were unavailable.</DataUnavailable>}
      <p className="subtle-note">Speech rhythm is one component of the confidence estimate. {rhythm.model}</p>
      {rhythm.timing && <p className="subtle-note">Vowel-duration variability (nPVI) {fmtDetailScore(rhythm.timing.vowel_duration_npvi)} across {rhythm.timing.segments} audio segment(s). Higher values indicate greater variation between adjacent vowel durations.</p>}
    </section>
    <section className="panel"><SectionTitle title="Visual engagement" subtitle="MediaPipe landmark-based gaze estimates"/>
      {gaze.eye_contact_ratio!=null?<><div className="metric-grid"><div className="small-metric"><span>Estimated eye contact</span><strong>{Math.round(gaze.eye_contact_ratio*100)}%</strong></div><div className="small-metric"><span>Gaze stability</span><strong>{gaze.gaze_stability==null?'—':`${Math.round(gaze.gaze_stability*100)}%`}</strong></div><div className="small-metric"><span>Frames sampled</span><strong>{gaze.frames_analyzed??'—'}</strong></div><div className="small-metric"><span>Face frames</span><strong>{gaze.valid_face_frames??'—'}</strong></div></div><p className="subtle-note">This is an uncalibrated webcam iris-position estimate, not a clinical eye-contact or confidence measurement.</p></>:<DataUnavailable>{report.media_type==='audio'?'Record video with a visible face to enable gaze analysis.':'Gaze analysis unavailable; check MediaPipe model and face visibility.'}</DataUnavailable>}
    </section>
    <section className="panel"><SectionTitle title="Pronunciation & fluency" subtitle="Microsoft Azure pronunciation assessment"/>
      {Object.keys(ps).length?<><MetricRow label="Overall pronunciation" value={ps.PronScore} color="#6057bd"/><MetricRow label="Accuracy" value={ps.AccuracyScore} color="#6057bd"/><MetricRow label="Fluency" value={ps.FluencyScore} color="#6057bd"/><MetricRow label="Completeness (scripted only)" value={ps.CompletenessScore} color="#6057bd"/><MetricRow label="Prosody" value={ps.ProsodyScore} color="#6057bd"/><p className="subtle-note">{pron.note || 'Segment aggregation is an approximation.'}</p></>:<DataUnavailable>Pronunciation is unavailable. Configure AZURE_SPEECH_KEY and AZURE_SPEECH_REGION to enable it.</DataUnavailable>}
    </section>
    </div>
    <div className="report-bottom-grid"><section className="panel feedback-panel"><SectionTitle title="Personalized feedback" subtitle="Practice suggestions based on your available indicators"/>
      {d.feedback ? <div className="feedback-columns">
        <section className="feedback-group feedback-strengths" aria-labelledby="feedback-strengths-title">
          <h3 id="feedback-strengths-title"><CheckCircle2 size={20} aria-hidden="true"/> What went well</h3>
          {feedback.strengths?.length ? <ul>{feedback.strengths.map((text, index) => <li key={index}><CheckCircle2 size={17} aria-hidden="true"/><span>{text}</span></li>)}</ul> : <p className="feedback-empty">No specific strengths were identified from the available signals.</p>}
        </section>
        <section className="feedback-group feedback-practice" aria-labelledby="feedback-practice-title">
          <h3 id="feedback-practice-title"><Lightbulb size={20} aria-hidden="true"/> What to practice</h3>
          {feedback.improvements?.length ? <ul>{feedback.improvements.map((text, index) => <li key={index}><ArrowRight size={17} aria-hidden="true"/><span>{text}</span></li>)}</ul> : <p className="feedback-empty">No specific practice suggestions were triggered by the available inputs.</p>}
        </section>
      </div> : <DataUnavailable>Personalized feedback is unavailable for this analysis.</DataUnavailable>}
    </section>
    <section className="panel transcript-panel"><SectionTitle title="Transcript" subtitle="Auto-generated by the speech recognition model"/>{audio.transcript?<blockquote className="transcript-text">“{audio.transcript}”</blockquote>:<DataUnavailable>There is no transcript for this recording.</DataUnavailable>}
      <div className="divider-light"/><div className="grammar-heading"><h3>Grammar notes</h3><span>{grammar.issue_count??0} issues</span></div>
      {grammar.issues?.length?<div className="grammar-list">{grammar.issues.slice(0,12).map((issue,i)=><div key={i}><strong>{issue.message||'Grammar suggestion'}</strong>{issue.suggestions?.length>0&&<p>Suggestions: {issue.suggestions.join(', ')}</p>}</div>)}</div>:<p className="subtle-note">{grammar.score==null?'Grammar analysis unavailable.':'No issues detected in the ASR-generated text.'}</p>}
    </section></div>
    {hasErrors&&<section className="panel errors-panel"><SectionTitle title="Integration warnings" subtitle="Some modules returned an error during processing"/>{report.errors.map((err,i)=><div className="integration-error" key={i}><TriangleAlert size={18}/><div><strong>{err.component||'Service'} · HTTP {err.status}</strong><p>{err.detail}</p></div></div>)}</section>}
    {user?.role === 'admin' && <LearnerFeedback feedback={report.user_feedback}/> }
    {user?.id === report.user_id && <FeedbackSurvey report={report} token={token} onSaved={feedback=>setReport(existing=>({...existing,user_feedback:feedback}))}/>}
    <div className="report-ending"><ShieldAlert size={18}/><p>These scores are experimental proxies. Confidence weights, visual gaze thresholds and language scoring need validation against consented human ratings before any high-stakes use.</p>{user?.role === 'user' && <Link to="/analyze" className="button secondary">Analyze another <ArrowRight size={17}/></Link>}</div>
  </>;
}

function FeedbackSurvey({ report, token, onSaved }) {
  const [ratings,setRatings] = useState({clarity:report.user_feedback?.clarity??3, usefulness:report.user_feedback?.usefulness??3, specificity:report.user_feedback?.specificity??3});
  const [comment,setComment] = useState(report.user_feedback?.comment??'');
  const [busy,setBusy] = useState(false);
  const [notice,setNotice] = useState('');
  async function submit(event) {
    event.preventDefault();setBusy(true);setNotice('');
    try {
      const response=await api(`/api/v1/reports/${encodeURIComponent(report.id)}/feedback`,{token,method:'POST',json:{...ratings,comment}});
      onSaved(response.user_feedback);setNotice('Thanks! Your feedback was saved to this report.');
    } catch(err) {setNotice(err.message);} finally {setBusy(false);}
  }
  return <section className="panel feedback-survey"><SectionTitle title="Help us evaluate the feedback" subtitle="Rate how clear, useful and specific the suggestions felt (research evaluation)."/>
    <form onSubmit={submit}>
      <div className="survey-ratings">{[{key:'clarity',label:'Clarity'},{key:'usefulness',label:'Usefulness'},{key:'specificity',label:'Specificity'}].map(item=><label key={item.key}><span>{item.label}</span><select value={ratings[item.key]} onChange={event=>setRatings(previous=>({...previous,[item.key]:Number(event.target.value)}))}>{[1,2,3,4,5].map(v=><option key={v} value={v}>{v} / 5</option>)}</select></label>)}</div>
      <label className="survey-comment"><span>Optional comment</span><textarea maxLength={500} rows={3} placeholder="What helped? What should improve?" value={comment} onChange={e=>setComment(e.target.value)}/></label>
      <div className="survey-footer"><span>{notice}</span><button disabled={busy} className="button secondary" type="submit">{busy?'Saving…':report.user_feedback?'Update feedback':'Save feedback'}</button></div>
    </form>
  </section>;
}

function LearnerFeedback({ feedback }) {
  return <section className="panel feedback-survey">
    <SectionTitle title="Learner feedback" subtitle="The learner’s evaluation of the personalized suggestions for this analysis."/>
    {feedback ? <>
      <div className="metric-grid">
        {[['Clarity', feedback.clarity], ['Usefulness', feedback.usefulness], ['Specificity', feedback.specificity]].map(([label, value]) => <div className="small-metric" key={label}><span>{label}</span><strong>{value ?? '—'} <small>/ 5</small></strong></div>)}
      </div>
      <h3>Comment</h3>
      <p className="learner-feedback-comment">{feedback.comment || 'No comment provided.'}</p>
      {feedback.submitted_at && <p className="subtle-note">Submitted {fmtDate(feedback.submitted_at)}</p>}
    </> : <p className="muted">The learner has not submitted feedback for this analysis yet.</p>}
  </section>;
}
