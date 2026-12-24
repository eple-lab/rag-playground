/**
 * 무엇: 데이터 목록 화면
 * 하는 일: 문서를 종류와 제목으로 찾고, 누르면 원문을 연다
 * 근거: docs/04-screens.md "데이터 목록"
 * 이력: 2026-12-24 처음 만듦
 */
import { useState } from 'react'
import { useApp } from '../../app/context'

export function DocumentsPage() {
  const { documents, dataset, openDocument } = useApp()
  const [type, setType] = useState('')
  const [word, setWord] = useState('')
  const key = word.trim().toLowerCase()
  const rows = documents.filter((d) => (!type || d.type === type) && d.title.toLowerCase().includes(key))
  const kinds = [['', '전체'], ...Object.entries(dataset.type_labels)] as [string, string][]
  return (
    <>
      <div className="sub">
        <input className="find" type="search" placeholder="제목으로 찾기" aria-label="제목으로 찾기" maxLength={100}
          value={word} onChange={(e) => setWord(e.target.value)} />
        <div className="picks">
          {kinds.map(([id, label]) => (
            <button key={id} className="tab" aria-pressed={type === id} onClick={() => setType(id)}>
              {label} {id ? documents.filter((d) => d.type === id).length : documents.length}
            </button>
          ))}
        </div>
        <span style={{ marginLeft: 'auto' }}>출처: 한국어 위키백과 · CC BY-SA</span>
      </div>
      <section className="card tw">
        {rows.length === 0 ? <div className="empty">맞는 문서가 없어요. 다른 제목으로 찾아 보세요.</div> : (
          <table>
            <thead><tr><th>제목</th><th>종류</th><th className="num">글자 수</th><th className="hide">첫 부분</th></tr></thead>
            <tbody>
              {rows.map((d) => (
                <tr key={d.id} className="hit" onClick={() => openDocument(d.title)}>
                  <td><button className="link"><b>{d.title}</b></button></td>
                  <td style={{ whiteSpace: 'nowrap' }}>{dataset.type_labels[d.type] ?? d.type}</td>
                  <td className="num">{d.chars.toLocaleString()}</td>
                  <td className="hide meta">{d.intro}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </>
  )
}
