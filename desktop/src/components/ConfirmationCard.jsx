import { useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import { ShieldCheck, CheckCircle2, XCircle } from 'lucide-react'

const FRIENDLY_ACTIONS = {
  smart_organize_folder: 'Sort files in a folder',
  write_file: 'Save changes to a file',
  safe_delete_file: 'Move a file to the Recycle Bin',
  execute_command: 'Run a command on your PC',
  repl_execute_python: 'Run Python code on your PC',
  repl_execute_powershell: 'Run PowerShell code on your PC',
  type_text: 'Type text into another app',
  press_key: 'Press keys in another app',
  open_url: 'Open a web page',
  fetch_webpage: 'Open a web page',
}

const HIGH_RISK = new Set(['HIGH_RISK', 'CRITICAL', 'HIGH'])
// Arguments that are the actual code or command: always shown in full, in a code box.
const CODE_FIELDS = new Set(['command', 'code', 'script'])
const LABELS = {
  path: 'File',
  directory_path: 'Folder',
  url: 'Web address',
  app_name: 'Program',
  content: 'New content',
  keys: 'Keys',
  text: 'Text',
  recipient: 'To',
  subject: 'Subject',
  setting: 'Setting',
}

function prettyValue(value) {
  if (value === null || value === undefined) return ''
  if (typeof value === 'string') return value.length > 400 ? value.slice(0, 400) + '…' : value
  return JSON.stringify(value)
}

// Asks the owner before Covemind does something that changes their computer or sends data out.
export default function ConfirmationCard({ confirmation, onApprove, onDeny }) {
  const [alwaysAllow, setAlwaysAllow] = useState(false)
  const [left, setLeft] = useState(confirmation?.timeout_seconds || 60)

  useEffect(() => {
    setAlwaysAllow(false)
    setLeft(confirmation?.timeout_seconds || 60)
    if (!confirmation) return undefined
    const timer = setInterval(() => setLeft((s) => Math.max(0, s - 1)), 1000)
    return () => clearInterval(timer)
  }, [confirmation?.confirmation_id])

  if (!confirmation) return null
  const { confirmation_id, tool, parameters, risk_level, risk_reason, summary } = confirmation
  const high = HIGH_RISK.has(risk_level)
  const canAlwaysAllow = confirmation.can_always_allow ?? !high
  const expired = left <= 0

  const action = summary || FRIENDLY_ACTIONS[tool] || `Use the “${String(tool || '').replace(/_/g, ' ')}” tool`
  const reason =
    risk_reason ||
    (high
      ? 'This can run code, change system settings or delete things. Only allow it if you asked for it.'
      : 'This changes something on your PC. Allow it if it matches what you asked for.')

  const entries = Object.entries(parameters || {}).filter(([, v]) => v !== null && v !== undefined && v !== '')
  const codeEntries = entries.filter(([k]) => CODE_FIELDS.has(k))
  const detailEntries = entries.filter(([k]) => !CODE_FIELDS.has(k))

  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.95, y: -20 }}
      animate={{ opacity: 1, scale: 1, y: 0 }}
      exit={{ opacity: 0, scale: 0.95, y: -20 }}
      role="alertdialog"
      aria-label="Permission request"
      className="absolute top-14 left-6 right-6 z-50 bg-black/95 backdrop-blur-2xl border border-amber-500/40 rounded-3xl p-6 shadow-[0_15px_45px_rgba(245,158,11,0.2)] flex flex-col gap-4 text-white"
      style={{ WebkitAppRegion: 'no-drag' }}
    >
      <div className="flex items-center justify-between border-b border-white/10 pb-3">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-full bg-amber-500/20 border border-amber-500/40 flex items-center justify-center text-amber-400">
            <ShieldCheck size={18} />
          </div>
          <div>
            <h3 className="text-sm font-semibold tracking-wide text-white">Covemind needs your permission</h3>
            <p className="text-[11px] text-gray-400" aria-live="polite">
              {expired ? 'This request expired, so nothing was done.' : `Nothing happens until you decide (${left}s left).`}
            </p>
          </div>
        </div>
        <span className="px-3 py-1 rounded-full text-[10px] font-bold tracking-widest bg-amber-500/20 text-amber-300 border border-amber-500/30 uppercase">
          {high ? 'High risk' : 'Check'}
        </span>
      </div>

      <div className="bg-white/5 rounded-2xl p-4 border border-white/5 flex flex-col gap-2">
        <span className="text-sm font-semibold text-cyan-300">{action}</span>
        <p className="text-xs text-gray-200 leading-relaxed">{reason}</p>
      </div>

      {detailEntries.length > 0 && (
        <dl className="grid grid-cols-[auto,1fr] gap-x-3 gap-y-1 text-[12px]">
          {detailEntries.map(([k, v]) => (
            <div key={k} className="contents">
              <dt className="text-gray-500">{LABELS[k] || k.replace(/_/g, ' ')}</dt>
              <dd className="text-gray-200 break-all">{prettyValue(v)}</dd>
            </div>
          ))}
        </dl>
      )}

      {codeEntries.map(([k, v]) => (
        <div key={k} className="bg-black/60 rounded-xl p-3 border border-white/5 font-mono text-[11px] max-h-40 overflow-y-auto">
          <p className="text-gray-500 text-[9px] uppercase tracking-wider mb-1">Exactly what will run</p>
          <pre className="text-gray-300 whitespace-pre-wrap break-all">{String(v)}</pre>
        </div>
      ))}

      <div className="flex items-center justify-between gap-3 pt-1">
        {canAlwaysAllow ? (
          <label className="flex items-center gap-2 text-[11px] text-gray-400 cursor-pointer">
            <input type="checkbox" checked={alwaysAllow} onChange={(e) => setAlwaysAllow(e.target.checked)} disabled={expired} />
            Always allow this action
          </label>
        ) : (
          <span className="text-[11px] text-gray-500">Covemind always asks before this kind of action.</span>
        )}
        <div className="flex items-center gap-3">
          <button
            onClick={() => onDeny(confirmation_id)}
            className="px-5 py-2.5 rounded-xl bg-red-500/20 hover:bg-red-500/30 text-red-300 border border-red-500/30 text-xs font-semibold tracking-wider transition-colors flex items-center gap-1.5"
          >
            <XCircle size={14} />
            {expired ? 'Close' : 'Don’t allow'}
          </button>
          {!expired && (
            <button
              onClick={() => onApprove(confirmation_id, canAlwaysAllow && alwaysAllow)}
              className="px-6 py-2.5 rounded-xl bg-emerald-500/30 hover:bg-emerald-500/40 text-emerald-300 border border-emerald-500/40 text-xs font-semibold tracking-wider transition-all flex items-center gap-1.5"
            >
              <CheckCircle2 size={14} />
              Allow
            </button>
          )}
        </div>
      </div>
    </motion.div>
  )
}
