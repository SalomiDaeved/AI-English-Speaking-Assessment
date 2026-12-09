import { useCallback, useEffect, useState } from 'react';
import { LockKeyhole, RefreshCw, Server, ShieldCheck } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { api } from '../lib/api';
import { Loading, Notice, PageHead, SectionTitle, StatusPill } from '../components/UI';

const services=[{id:'auth',title:'Authentication',detail:'MongoDB user accounts and JWT authorization'},{id:'audio',title:'Audio & rhythm',detail:'Faster Whisper and trained 1D-CNN proxy model'},{id:'visual',title:'Visual confidence',detail:'MediaPipe face landmarks and confidence fusion'},{id:'language',title:'Language & feedback',detail:'LanguageTool, Azure pronunciation and suggestions'}];
export default function System() {
  const {token,user}=useAuth();
  const isAdmin = user?.role === 'admin';
  const [status,setStatus]=useState(null);
  const [busy,setBusy]=useState(true);
  const [error,setError]=useState('');
  const check = useCallback(async () => {
    setBusy(true);
    setError('');
    try {
      setStatus(await api('/api/v1/system/status', { token }));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }, [token]);
  useEffect(() => { if (isAdmin) check(); }, [isAdmin, check]);
  return <><PageHead eyebrow="WORKSPACE SETTINGS" title="Services & privacy" subtitle="Understand the modules powering your speaking analysis."/>
    {isAdmin && <section className="panel service-panel"><SectionTitle title="Microservice status" subtitle="HTTP connectivity checks — does not guarantee AI providers are configured" action={<button className="button secondary button-sm" onClick={check}><RefreshCw size={16}/> Recheck</button>}/>
      {error&&<Notice tone="warning">{error}</Notice>}
      {busy?<Loading text="Checking connected services…"/>:<div className="service-grid">{services.map(service=><div className="service-card" key={service.id}><div className="service-icon"><Server size={21}/></div><div><strong>{service.title}</strong><p>{service.detail}</p></div><StatusPill status={status?.services?.[service.id]||'unknown'}/></div>)}</div>}
    </section>}
    <div className="settings-grid"><section className="panel"><div className="settings-icon"><ShieldCheck size={23}/></div><h2>How your data is handled</h2><p>Reports store transcripts, scores, feedback and a recording path in MongoDB. The recording is stored on the backend for playback. Recording owners can play or download their own files. Administrators can access another user’s recording when that user opts in to reviewer access.</p><p>Reports can be deleted in History. Admin accounts are authorized to view all saved reports.</p><p className="subtle-note">This is prototype-level privacy handling, not a substitute for institutional ethics approval, encrypted backups or a retention policy.</p></section>
      <section className="panel"><div className="settings-icon lavender"><LockKeyhole size={23}/></div><h2>Your account</h2><div className="account-rows"><div><span>Name</span><strong>{user?.name}</strong></div><div><span>Email</span><strong>{user?.email}</strong></div><div><span>Role</span><strong>{user?.role}</strong></div><div><span>Session</span><strong>JWT · current browser tab</strong></div></div><p className="subtle-note">Access tokens are stored in browser session storage for this research prototype. Production deployments should use a hardened authentication strategy.</p></section></div>
    {isAdmin && <Notice tone="warning">Azure pronunciation requires AZURE_SPEECH_KEY and AZURE_SPEECH_REGION. The visual service needs the Face Landmarker file; the audio service downloads Whisper weights on first use. “Online” is not equivalent to fully configured.</Notice>}
  </>;
}
