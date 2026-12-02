const assert=require('assert');const fs=require('fs');const vm=require('vm');
const types={};
const ctx={
  console:{info(){}},
  customElements:{define(key,klass){types[key]=klass},get(key){return types[key]}},
  HTMLElement:class {constructor(){this.isConnected=true;}attachShadow(){this.shadowRoot={innerHTML:'',querySelectorAll(){return []}};return this.shadowRoot;}},
  window:{customCards:[]},
  document:{createElement(){return {}}},
  requestAnimationFrame(callback){setTimeout(callback,0);return 1;},
  cancelAnimationFrame(){},setTimeout,
  CustomEvent:class{}
};
const code=fs.readFileSync(__dirname+'/../custom_components/ricoh_im4500/www/ricoh-im-c4500-card.js','utf8');
vm.runInNewContext(code,ctx,{filename:'ricoh-card.js'});
assert.equal(ctx.window.customCards.length,4,'four cards registered');
for(const key of ['ricoh-im-c4500-card','ricoh-im-c4500-alerts','ricoh-im-c4500-counters','ricoh-im-c4500-quota'])assert(types[key],key);
const e=(key,state,attrs={})=>({state:String(state),entity_id:'sensor.ricoh_'+key,attributes:{ricoh_host:'192.168.1.50',ricoh_metric_key:key,...attrs}});
const values={summary_copy_color:18077,summary_copy_bw:71971,summary_print_color:323964,summary_print_bw:102167,summary_color_total:342041,summary_bw_total:174138,toner_black:30,toner_cyan:50,toner_magenta:60,toner_yellow:40,printer_problem:'off',printer_warning:'off',active_alerts:0,current_error_message:'Không có cảnh báo'};
const objs=Object.entries(values).map(([k,v])=>e(k,v,k==='active_alerts'?{alerts:[]}:{}));
const card=new types['ricoh-im-c4500-card']();card.setConfig({title:'Ricoh IM C4500',host:'192.168.1.50'});card.hass={states:Object.fromEntries(objs.map(o=>[o.entity_id,o]))};
setTimeout(()=>{
 const html=card.shadowRoot.innerHTML;
 for(const n of ['18.077','71.971','323.964','102.167','342.041','174.138'])assert(html.includes(n),n);
 for(const x of ['Black','Cyan','Magenta','Yellow'])assert(html.includes(x));
 assert(html.includes('hoạt động bình thường'));
 const alert=new types['ricoh-im-c4500-alerts']();alert.setConfig({title:'Lỗi máy'});
 const newItems=[...objs.filter(o=>o.attributes.ricoh_metric_key!=='printer_problem'&&o.attributes.ricoh_metric_key!=='active_alerts'),e('printer_problem','on'),e('active_alerts',1,{alerts:[{message:'Paper <Jam> & Door',code:8,severity:3}]})];
 alert.hass={states:Object.fromEntries(newItems.map(o=>[o.entity_id,o]))};
 setTimeout(()=>{
 const h=alert.shadowRoot.innerHTML;
 assert(h.includes('ĐANG LỖI'));
 assert(h.includes('Paper &lt;Jam&gt; &amp; Door'),'HTML must be escaped');
 assert(!h.includes('Paper <Jam>'));
 const quota=new types['ricoh-im-c4500-quota']();
 quota.setConfig({host:'192.168.1.50'});
 quota.hass={states:Object.fromEntries([...objs,e('quota_period_date','2026-11-21',{ricoh_entry_id:'test_entry',baseline:{bw:174138,color:342041,date:'2026-11-21'},quota_limits:{bw_warning:2000,color_warning:450,bw_limit:2500,color_limit:500},history:[]}),e('quota_bw_used',562),e('quota_color_used',469)].map(o=>[o.entity_id,o]))};
 setTimeout(()=>{
  const hq=quota.shadowRoot.innerHTML;
  assert(hq.includes('NHẬP SỐ CHỐT KỲ TRƯỚC'));
  assert(hq.includes('174138') && hq.includes('342041'));
  assert(hq.includes('Chốt kỳ mới'));
  assert(hq.includes('469'));
  console.log('PASS: card picker, six printed totals, toner, faults, quota form, XSS-safe strings');
 },20);
 },20);
},20);
