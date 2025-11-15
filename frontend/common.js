const cfgKeys = ["apiBase","apiKey","model","sessionId","topK","temp"]
const cfgGet = ()=>{
  const r = {}
  cfgKeys.forEach(k=>{r[k]=localStorage.getItem(k) || ""})
  if(!r.model) r.model = "deepseek-chat"
  if(!r.sessionId) r.sessionId = "s1"
  if(!r.topK) r.topK = "6"
  if(!r.temp) r.temp = "0.2"
  return r
}
const cfgSet = (obj)=>{
  Object.keys(obj).forEach(k=>{if(cfgKeys.includes(k)) localStorage.setItem(k, obj[k])})
}
const api = (path, method, body)=>fetch(path,{method,headers:{'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined}).then(r=>r.json())
const apiOk = (path, method, body)=>fetch(path,{method,headers:{'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined}).then(async r=>{const j=await r.json().catch(()=>null);if(!r.ok) throw j||{error:true};return j})
