/**
 * 무엇: 팝업
 * 하는 일: 브라우저의 dialog를 써서 Esc로 닫히고, 닫으면 누르기 전 자리로 돌아간다
 * 근거: docs/04-screens.md "팝업"
 * 이력: 2026-12-24 처음 만듦
 */
import { useEffect, useRef, type ReactNode } from 'react'

interface Props {
  title: string
  children: ReactNode
  onClose: () => void
  wide?: boolean
  /** 있으면 확인 팝업이 된다. 처음 선택은 늘 취소다 */
  confirm?: { label: string; danger?: boolean; run: () => void }
}

export function Dialog({ title, children, onClose, wide, confirm }: Props) {
  const ref = useRef<HTMLDialogElement>(null)
  const cancel = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    const dialog = ref.current!
    dialog.showModal()
    cancel.current?.focus()
    return () => dialog.close()
  }, [])

  const close = () => ref.current?.close()
  return (
    <dialog ref={ref} className={wide ? 'wide' : ''} aria-label={title}
      // 개발 모드(StrictMode)는 열고 닫고 다시 연다. 다시 열렸으면 앞의 닫힘 알림은 무시한다
      onClose={() => { if (!ref.current?.open) onClose() }}
      onClick={(e) => { if (e.target === ref.current) close() }}>
      <div className="dl">
        <div><h2 style={{ fontSize: 18 }}>{title}</h2></div>
        <div className="b">{children}</div>
        <div className="f">
          <button ref={cancel} className="btn" onClick={close}>{confirm ? '취소' : '닫기'}</button>
          {confirm && (
            <button className={`btn ${confirm.danger ? 'danger' : 'main'}`}
              onClick={() => { close(); confirm.run() }}>{confirm.label}</button>
          )}
        </div>
      </div>
    </dialog>
  )
}
