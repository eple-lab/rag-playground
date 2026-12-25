/**
 * 무엇: 웹 검색 스위치
 * 하는 일: 켜면 무엇이 밖으로 나가고 얼마가 드는지 함께 보여 준다. 새로 열면 늘 꺼져 있다
 * 근거: docs/decisions/0019-web-search.md
 * 이력: 2026-12-25 처음 만듦
 */
interface Props { on: boolean; setOn: (on: boolean) => void; max: number; note?: string }

export function WebSwitch({ on, setOn, max, note }: Props) {
  return (
    <div className="sub">
      <label className="pick"><input type="checkbox" role="switch" checked={on} onChange={(e) => setOn(e.target.checked)} />웹 검색</label>
      <span>{on ? `자료에 없으면 웹에서 찾아요. 최대 ${max}번, 한 번에 1센트쯤 더 들어요. 검색어가 밖으로 나가요.` : '꺼져 있어요. 자료 안에서만 찾아요.'}{note && ` ${note}`}</span>
    </div>
  )
}
