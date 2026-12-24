/**
 * 무엇: 화면 테스트의 준비물
 * 하는 일: jsdom에 없는 브라우저 기능(dialog, scrollIntoView)을 채우고, 테스트마다 깨끗하게 시작한다
 * 이력: 2026-12-24 처음 만듦
 */
import { cleanup } from '@testing-library/react'
import { afterEach, beforeEach } from 'vitest'

HTMLDialogElement.prototype.showModal = function () { this.setAttribute('open', '') }
HTMLDialogElement.prototype.close = function () {
  if (!this.hasAttribute('open')) return
  this.removeAttribute('open')
  // 브라우저는 닫힘을 바로가 아니라 다음 차례에 알린다
  setTimeout(() => this.dispatchEvent(new Event('close')))
}
Element.prototype.scrollIntoView = () => {}

beforeEach(() => { localStorage.clear(); window.location.hash = '' })
afterEach(cleanup)
