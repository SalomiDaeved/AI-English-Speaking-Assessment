import { AlertTriangle, CheckCircle2, ChevronRight, ClipboardList, LoaderCircle, Sparkles } from 'lucide-react';
import { fmtScore } from '../lib/api';

export function Logo({ large = false }) {
  return <span className={'brand ' + (large ? 'brand-large' : '')}>
    <span className="brand-symbol"><svg viewBox="0 0 32 32" fill="none" aria-hidden="true"><rect x="3" y="13" width="4" height="8" rx="2" fill="currentColor"/><rect x="10" y="6" width="4" height="22" rx="2" fill="currentColor"/><rect x="17" y="10" width="4" height="14" rx="2" fill="currentColor"/><rect x="24" y="3" width="4" height="26" rx="2" fill="currentColor"/></svg></span>
    <span>Speaking<span className="brand-accent">Insight</span></span>
  </span>;
}
export function PageHead({ eyebrow, title, subtitle, action }) {
  return <header className="page-head"><div>{eyebrow && <div className="eyebrow">{eyebrow}</div>}<h1>{title}</h1>{subtitle && <p>{subtitle}</p>}</div>{action && <div className="page-head-action">{action}</div>}</header>;
}
export function StatusPill({ status }) {
  return <span className={'status-pill ' + (status === 'complete' || status === 'online' || status === 'active' ? 'status-ok' : status === 'partial' ? 'status-warn' : status === 'unavailable' ? 'status-bad' : 'status-neutral')}>
    <span className="status-dot" />{status || 'unknown'}
  </span>;
}
export function ScoreRing({ score, label, color = '#147d70', size = 'large', description }) {
  const available = typeof score === 'number' && Number.isFinite(score);
  const val = available ? Math.max(0, Math.min(100, score)) : 0;
  return <div className={'score-card score-' + size}>
    <div className="score-ring" style={{ '--score': `${val}%`, '--ring-color': color }}>
      <div className="score-ring-center"><strong>{fmtScore(score)}</strong><span>{available ? '/ 100' : 'No score'}</span></div>
    </div>
    <div className="score-label">{label}</div>
    {description && <div className="score-description">{description}</div>}
  </div>;
}
export function MetricRow({ label, value, max = 100, suffix = '', color = '#147d70' }) {
  const available = typeof value === 'number' && Number.isFinite(value);
  return <div className="metric-row"><div className="metric-line"><span>{label}</span><strong>{available ? `${Number(value.toFixed(1))}${suffix}` : 'N/A'}</strong></div><div className="meter"><span style={{ width: `${available ? Math.max(0, Math.min(100, value/max*100)) : 0}%`, backgroundColor: color }}/></div></div>;
}
export function EmptyState({ title, text, action, icon: Icon = ClipboardList }) {
  return <div className="empty-state"><div className="empty-icon"><Icon size={27}/></div><h3>{title}</h3><p>{text}</p>{action}</div>;
}
export function Loading({ text = 'Loading your workspace…' }) {
  return <div className="loading-state"><LoaderCircle size={29} className="spin"/><p>{text}</p></div>;
}
export function Notice({ children, tone = 'info' }) {
  return <div className={'notice notice-' + tone}>{tone === 'warning' ? <AlertTriangle size={19}/> : tone === 'success' ? <CheckCircle2 size={19}/> : <Sparkles size={19}/>}<div>{children}</div></div>;
}
export function Breadcrumb({ children }) { return <div className="breadcrumb">{children}<ChevronRight size={13}/></div>; }
export function SectionTitle({ title, subtitle, action }) {return <div className="section-head"><div><h2>{title}</h2>{subtitle && <p>{subtitle}</p>}</div>{action}</div>;}
