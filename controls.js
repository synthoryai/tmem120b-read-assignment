const chart=document.getElementById('chart'),zoom=document.getElementById('zoom')
const views=Array.from(chart.querySelectorAll('button[data-view]'))
function choose(button){
 for(const item of views){
  item.setAttribute('aria-pressed',String(button===item))
  document.getElementById(item.dataset.view).hidden=item!==button
 }
}
views.forEach((button,i)=>{
 button.onclick=()=>choose(button)
 button.onkeydown=e=>{
  if(['ArrowLeft','ArrowRight'].includes(e.key)){
   e.preventDefault()
   const other=views[(i+(e.key==='ArrowLeft'?-1:1)+views.length)%views.length]
   choose(other);other.focus()
  }
 }
})
choose(views[0])
function enlarge(value){
 chart.classList.toggle('big',value)
 zoom.setAttribute('aria-pressed',String(value))
 zoom.textContent=value?'Close':'Enlarge'
 for(const el of document.querySelectorAll('header,main>:not(article)'))el.inert=value
 zoom.focus()
}
zoom.onclick=()=>enlarge(!chart.classList.contains('big'))
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&chart.classList.contains('big'))enlarge(false)})
window.addEventListener('beforeprint',()=>{if(chart.classList.contains('big'))enlarge(false)})
