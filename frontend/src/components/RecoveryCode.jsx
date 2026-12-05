import { useState } from 'react'

// Shows a recovery code once. The person must tick the box before they can continue.
export default function RecoveryCode({ code, onContinue, buttonLabel = 'Continue' }) {
  const [saved, setSaved] = useState(false)
  const [copied, setCopied] = useState(false)

  async function copy() {
    try {
      await navigator.clipboard.writeText(code)
      setCopied(true)
    } catch {
      /* the code is on screen, they can write it down */
    }
  }

  return (
    <div className="recovery">
      <p className="muted">
        This is your <strong>recovery code</strong>. If you ever forget your password, this code is the only way to get
        back in. We cannot show it again, so save it now: take a screenshot, write it down or copy it somewhere safe.
      </p>
      <div className="code-box" aria-live="polite">
        {code}
      </div>
      <div className="actions">
        <button type="button" className="btn btn-small" onClick={copy}>
          {copied ? 'Copied' : 'Copy code'}
        </button>
      </div>
      <label className="check">
        <input type="checkbox" checked={saved} onChange={(e) => setSaved(e.target.checked)} />
        <span>I have saved my recovery code</span>
      </label>
      <button type="button" className="btn btn-primary btn-block" disabled={!saved} onClick={onContinue}>
        {buttonLabel}
      </button>
    </div>
  )
}
