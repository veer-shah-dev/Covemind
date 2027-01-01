import { useEffect, useState } from 'react'

/** [on, setOn] for "Start with Windows". `on` is null where it doesn't apply (browser, development). */
export default function useAutostart(isOpen) {
  const [on, setOn] = useState(null)
  useEffect(() => {
    if (isOpen && window.jarvis?.getAutostart) window.jarvis.getAutostart().then(setOn).catch(() => setOn(null))
  }, [isOpen])
  return [on, (value) => window.jarvis.setAutostart(value).then(setOn).catch(() => {})]
}
