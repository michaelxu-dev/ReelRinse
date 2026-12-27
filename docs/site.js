const $ = id => document.getElementById(id)
const player = $('player')
const video = player.querySelector('video')
const canvas = player.querySelector('canvas')
const ctx = canvas.getContext('2d', {alpha:false})
const cover = new Image()
const split = $('split')
const seek = $('seek')
const langSwitch = $('lang')
const play = $('play')
let zh = (new URLSearchParams(location.search).get('lang') || navigator.language).startsWith('zh')
let windows = false
let failed = false
let playbackId = 0

function render() {
  const source = !failed && video.readyState >= 2 ? video : cover
  if (source === cover && !cover.naturalWidth) return
  const {width:w,height:h} = canvas
  const x = Math.round(w * Number(split.value) / 100)
  if (x) ctx.drawImage(source,0,0,x,h,0,0,x,h)
  if (x < w) ctx.drawImage(source,w+x,0,w-x,h,x,0,w-x,h)
}
function compare(value) {
  split.value = value
  player.style.setProperty('--split', split.value+'%')
  $('before').setAttribute('aria-pressed',Number(split.value) === 100)
  $('after').setAttribute('aria-pressed',Number(split.value) === 0)
  const p = Math.round(Number(split.value))
  split.setAttribute('aria-valuetext',zh ? '原片 '+p+'%' : p+'% original')
  render()
}
function refreshLabels() {
  play.setAttribute('aria-label',video.paused ? (zh?'播放':'Play') : (zh?'暂停':'Pause'))
  $('full').setAttribute('aria-label',player.classList.contains('expanded') || document.fullscreenElement
    ? (zh?'退出全屏':'Exit fullscreen') : (zh?'放大播放器':'Expand player'))
  if (failed) $('hint').textContent = zh?'视频播放失败，仍可拖动查看静态对比。':'Video unavailable. Drag to compare stills.'
}
function translate() {
  document.documentElement.lang = zh?'zh-Hans':'en'
  document.title = zh?'ReelRinse 帧干净 — 本地视频去水印':'ReelRinse — Local video watermark removal'
  document.querySelectorAll('[data-zh]').forEach(el => {
    if (!el.dataset.en) el.dataset.en = el.textContent
    el.textContent = zh ? el.dataset.zh : el.dataset.en
  })
  document.querySelectorAll('[data-label]').forEach(el => {
    if (!el.dataset.enlabel) el.dataset.enlabel = el.getAttribute('aria-label')
    el.setAttribute('aria-label',zh?el.dataset.label:el.dataset.enlabel)
  })
  refreshLabels()
  compare(split.value)
}
langSwitch.onclick = () => {
  zh = !zh
  translate()
  const url = new URL(location.href)
  url.searchParams.set('lang',zh?'zh':'en')
  try { history.replaceState(null,'',url) } catch {}
}
split.oninput = () => compare(split.value)
$('before').onclick = () => compare(Number(split.value)===100 ? 51 : 100)
$('after').onclick = () => compare(Number(split.value)===0 ? 51 : 0)
cover.onload = render
cover.src = 'assets/compare.jpg'
function tick(id) {
  if (id !== playbackId) return
  render()
  if (!video.paused) {
    if (video.requestVideoFrameCallback) video.requestVideoFrameCallback(() => tick(id))
    else requestAnimationFrame(() => tick(id))
  }
}
function progress() {
  const t = video.currentTime
  seek.value = t
  seek.style.setProperty('--time',t / 8 * 100 + '%')
  $('current').textContent = '0:0' + Math.floor(t)
}
video.onloadeddata = render
video.onseeked = () => {render(); progress()}
video.ontimeupdate = progress
video.onplay = () => {player.classList.add('playing');refreshLabels();tick(++playbackId)}
video.onpause = () => {player.classList.remove('playing');refreshLabels();render()}
video.onerror = () => {
  failed = true
  play.disabled = seek.disabled = true
  refreshLabels()
  render()
}
play.onclick = () => video.paused ? video.play().catch(()=>refreshLabels()) : video.pause()
seek.oninput = () => {video.currentTime = Number(seek.value);progress()}
$('full').onclick = async () => {
  if (document.fullscreenElement) return document.exitFullscreen()
  if (!player.classList.contains('expanded') && document.fullscreenEnabled) {
    try {await player.requestFullscreen();return} catch {}
  }
  player.classList.toggle('expanded')
  refreshLabels()
}
document.addEventListener('fullscreenchange',refreshLabels)
document.addEventListener('keydown',e => {
  if (e.key === 'Escape') { player.classList.remove('expanded');refreshLabels() }
})
document.addEventListener('visibilitychange',() => {if (document.hidden) video.pause()})
const unixCode = $('cmd').textContent
function selectOS(win) {
  windows = win
  $('win').setAttribute('aria-pressed',windows)
  $('unix').setAttribute('aria-pressed',!windows)
  $('cmd').textContent = !windows ? unixCode : unixCode.replace('python3','py')
    .replaceAll('.venv/bin/python','.\\.venv\\Scripts\\python.exe')
}
$('win').onclick = () => selectOS(true)
$('unix').onclick = () => selectOS(false)
$('copycode').onclick = async () => {
  const label = $('copycode').querySelector('span')
  try {
    await navigator.clipboard.writeText($('cmd').textContent)
    label.textContent = zh?'已复制':'Copied'
  } catch {
    const range = document.createRange()
    range.selectNodeContents($('cmd'))
    getSelection().removeAllRanges()
    getSelection().addRange(range)
    label.textContent = zh?'已选中':'Selected'
  }
  setTimeout(()=>{label.textContent = zh?'复制':'Copy'},1700)
}
selectOS(navigator.platform.includes('Win'))
translate()
if (!matchMedia('(prefers-reduced-motion: reduce)').matches) video.play().catch(()=>{})
