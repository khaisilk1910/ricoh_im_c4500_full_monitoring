/* Ricoh IM C4500 Full Monitoring – Lovelace custom card v0.3.0
 * Vanilla Web Component: no dependencies, no timers, no SNMP or network calls.
 * Uses real Home Assistant entities and never invents unavailable readings.
 */
const VERSION = '0.3.0';
const ID = 'ricoh-im-c4500-card';
const hostLabel = (h) => (h || '').trim();
const safe = (v) => String(v ?? '').replace(/[&<>"']/g, x => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[x]));
const numeric = (s) => {
  if (!s || s.state === 'unknown' || s.state === 'unavailable') return null;
  const v = Number(s.state);
  return Number.isFinite(v) && v >= 0 ? v : null;
};
const fnum = (v) => v === null || v === undefined ? '—' : new Intl.NumberFormat('vi-VN', {maximumFractionDigits: 1}).format(v);
const entity = (states, key) => states?.[key] ?? null;
const known = (s) => s && s.state !== 'unknown' && s.state !== 'unavailable';
const on = (s) => known(s) && s.state === 'on';
const counters = [
  {key: 'summary_copy_color', fallback:'ricoh_counter_5', title:'Copy màu', tone:'color'},
  {key: 'summary_copy_bw', fallback:'ricoh_counter_3', title:'Copy đen trắng', tone:'mono'},
  {key: 'summary_print_color', fallback:'ricoh_counter_11', title:'Printer màu', tone:'color'},
  {key: 'summary_print_bw', fallback:'ricoh_counter_9', title:'Printer đen trắng', tone:'mono'}
];
const toners = [
  {key:'toner_black', name:'Black', code:'K', color:'#242936'},
  {key:'toner_cyan', name:'Cyan', code:'C', color:'#07A9E2'},
  {key:'toner_magenta', name:'Magenta', code:'M', color:'#E13B90'},
  {key:'toner_yellow', name:'Yellow', code:'Y', color:'#E3B83B'}
];
const CSS = `
:host{display:block;min-width:0;font-family:var(--paper-font-body1_-_font-family,Inter,Roboto,Arial,sans-serif)}
ha-card{--rc-ink:#162235;--rc-sub:#778498;--rc-rule:#e9edf4;--rc-base:#fff;--rc-pane:#f6f8fc;--rc-soft:#eef2f8;--rc-accent:#53647d;--rc-glow:#f0f4fa;display:block;border-radius:24px;overflow:hidden;background:var(--rc-base);color:var(--rc-ink);border:1px solid var(--rc-rule);box-shadow:0 18px 45px rgba(24,39,64,.09),0 2px 6px rgba(24,39,64,.04);transition:box-shadow .25s ease}
ha-card.theme-dark{--rc-ink:#f0f3f9;--rc-sub:#a5b2c4;--rc-rule:#30394a;--rc-base:#1a2130;--rc-pane:#222c3e;--rc-soft:#2b3548;--rc-accent:#bacce7;--rc-glow:#293447;box-shadow:0 20px 50px rgba(0,0,0,.23)}
ha-card.theme-auto{--rc-ink:var(--primary-text-color,#162235);--rc-sub:var(--secondary-text-color,#778498);--rc-base:var(--card-background-color,#fff);--rc-rule:var(--divider-color,#e9edf4);--rc-pane:var(--secondary-background-color,#f5f7fb);--rc-soft:var(--primary-background-color,#eef2f8);--rc-accent:var(--primary-text-color,#53647d);--rc-glow:var(--secondary-background-color,#f0f4fa)}
*{box-sizing:border-box}.shell{padding:22px 23px 20px}.header{display:flex;gap:16px;align-items:center;justify-content:space-between}.product{display:flex;gap:14px;min-width:0;align-items:center}.product-icon{width:56px;height:56px;border-radius:18px;display:grid;place-items:center;flex-shrink:0;background:linear-gradient(145deg,#202b3d,#394b65);box-shadow:0 9px 18px rgba(12,25,48,.19);color:white}.product-icon ha-icon{--mdc-icon-size:30px}.brand-small{font-size:10px;letter-spacing:.17em;font-weight:800;color:var(--rc-sub)}.name{font-size:20px;letter-spacing:-.65px;font-weight:780;line-height:1.24;margin-top:3px}.subtext{color:var(--rc-sub);font-size:11px;margin-top:5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.pill{display:flex;align-items:center;gap:7px;white-space:nowrap;padding:8px 11px;border-radius:999px;background:#e9f7f2;color:#18775c;font-size:11px;font-weight:720;border:1px solid #d4eee2}.pill.offline{background:#fff3e5;color:#b26c1e;border-color:#f4e0c5}.pill.bad{background:#fff0f0;color:#b53037;border-color:#ffd9d9}.pill.unknown{background:var(--rc-pane);color:var(--rc-sub);border:1px solid var(--rc-rule)}.status-dot{width:7px;height:7px;border-radius:50%;background:currentColor}.rule{height:1px;background:var(--rc-rule);margin:20px 0}.section-title{display:flex;gap:9px;justify-content:space-between;align-items:center;margin-bottom:14px}.section-title .left{display:flex;align-items:center;gap:9px;font-size:12px;font-weight:770;letter-spacing:.045em}.section-title ha-icon{--mdc-icon-size:18px;color:var(--rc-sub)}.section-title .aside{font-size:11px;color:var(--rc-sub)}
.counter-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}.counter-item{appearance:none;text-align:left;cursor:pointer;padding:16px 14px 15px;min-width:0;border:1px solid var(--rc-rule);background:var(--rc-pane);border-radius:15px;color:inherit;display:flex;flex-direction:column;gap:7px;transition:transform .2s,border-color .2s}.counter-item:hover{border-color:#a2b3d1;transform:translateY(-2px)}.counter-item:focus-visible{outline:2px solid #7795d1;outline-offset:2px}.counter-top{display:flex;justify-content:space-between;gap:6px;align-items:center}.counter-label{font-size:11px;font-weight:640;color:var(--rc-sub)}.counter-num{font-size:clamp(20px,4vw,27px);font-weight:800;letter-spacing:-.7px;font-variant-numeric:tabular-nums}.counter-icon{display:flex;align-items:center;justify-content:center;width:25px;height:25px;border-radius:9px;background:var(--rc-soft);color:var(--rc-sub)}.counter-icon ha-icon{--mdc-icon-size:15px}.color-chip{background:linear-gradient(120deg,#00afd8 0%,#e33984 55%,#f4c24f 100%);height:3px;width:28px;border-radius:6px}.bw-chip{height:3px;width:28px;border-radius:6px;background:linear-gradient(90deg,#2a3445,#94a0b1)}
.total-strip{display:grid;grid-template-columns:1fr 1fr;background:linear-gradient(125deg,#202d42,#34465f);color:white;border-radius:16px;margin-top:10px;padding:15px 3px}.total-box{padding:4px 14px 2px}.total-box+.total-box{border-left:1px solid rgba(255,255,255,.2)}.total-label{font-size:11px;color:#c8d2e1;font-weight:660}.total-val{font-size:clamp(21px,4vw,28px);font-weight:790;letter-spacing:-.8px;margin-top:6px;font-variant-numeric:tabular-nums}.total-note{font-size:10px;color:#9caec7;margin-top:4px}
.alert{border-radius:15px;border:1px solid #f8cecd;background:linear-gradient(135deg,#fff2f0,#fffbfa);padding:15px 16px;color:#8b2b2c}.alert.warning{background:linear-gradient(135deg,#fff7e9,#fffdfa);border-color:#eedbbd;color:#8b6120}.alert.neutral{background:var(--rc-pane);border-color:var(--rc-rule);color:var(--rc-sub)}.alert.good{background:linear-gradient(130deg,#eef9f5,#f8fffc);border-color:#d4e9df;color:#20705c}.alert-head{display:flex;align-items:center;gap:10px}.alert-head ha-icon{--mdc-icon-size:20px}.alert-head b{font-size:13px}.alert-head span{margin-left:auto;font-size:11px;opacity:.82}.alert-desc{font-size:12px;margin:8px 0 0 30px;line-height:1.55;overflow-wrap:anywhere}.alert-list{margin:10px 0 0 30px;padding:0;list-style:none;display:grid;gap:8px}.alert-line{display:flex;gap:8px;align-items:flex-start;font-size:12px;line-height:1.4}.error-code{font-size:10px;padding:2px 6px;border-radius:6px;background:rgba(136,45,45,.10);font-weight:760}.disclosure{font-size:11px;margin:9px 0 0 30px;opacity:.7}
.toner-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.toner-item{background:var(--rc-pane);border:1px solid var(--rc-rule);border-radius:14px;padding:13px}.toner-head{display:flex;align-items:center;gap:8px}.toner-dot{width:10px;height:10px;flex:none;border-radius:50%;box-shadow:0 1px 3px #0002}.toner-name{font-size:11px;color:var(--rc-sub);font-weight:650;flex:1}.toner-pct{font-size:14px;font-weight:800;font-variant-numeric:tabular-nums}.toner-track{width:100%;height:7px;border-radius:8px;background:var(--rc-rule);overflow:hidden;margin-top:12px}.toner-fill{height:100%;border-radius:8px;transition:width .4s ease}.toner-caption{font-size:10px;color:var(--rc-sub);margin-top:7px}.footer{display:flex;justify-content:space-between;gap:8px;align-items:center;margin-top:19px;color:var(--rc-sub);font-size:10px}.footer ha-icon{--mdc-icon-size:13px}.footer-left{display:flex;align-items:center;gap:5px}.missing{border:1px dashed var(--rc-rule);border-radius:14px;padding:28px 18px;color:var(--rc-sub);font-size:12px;text-align:center;line-height:1.6}.missing ha-icon{display:block;margin:0 auto 10px;--mdc-icon-size:36px}.compact .shell{padding:16px}.compact .rule{margin:14px 0}.compact .counter-item{padding:11px}.compact .product-icon{width:44px;height:44px;border-radius:14px}.compact .name{font-size:17px}
@media(max-width:410px){.shell{padding:15px}.header{gap:7px}.product{gap:9px}.product-icon{width:45px;height:45px;border-radius:13px}.product-icon ha-icon{--mdc-icon-size:24px}.name{font-size:17px}.pill{padding:6px 8px;font-size:10px}.counter-grid,.toner-grid{gap:8px}.counter-item,.toner-item{padding:12px}.total-box{padding:4px 10px}}
`;

function pickAlertLines(map) {
  const arr = [];
  const active = entity(map,'active_alerts');
  const entries = active?.attributes?.alerts;
  if (Array.isArray(entries)) for (const a of entries.slice(0,6)) {
    const message = String(a.message || 'Cảnh báo SNMP');
    const code = a.code == null ? '' : String(a.code);
    arr.push({message,code});
  }
  if (on(entity(map,'paper_jam')) && !arr.some(x=>/kẹt|jam/i.test(x.message))) arr.push({message:'Kẹt giấy',code:''});
  if (on(entity(map,'paper_empty')) && !arr.some(x=>/hết giấy|paper/i.test(x.message))) arr.push({message:'Hết giấy',code:''});
  if (on(entity(map,'any_cover_open'))) {
    const covers = entity(map,'any_cover_open')?.attributes?.open_covers;
    arr.push({message:Array.isArray(covers) && covers.length ? 'Nắp đang mở: ' + covers.join(', ') : 'Có nắp máy đang mở',code:''});
  }
  const hr = entity(map,'hr_printer_error_bits');
  if (known(hr) && hr.state !== 'Không có lỗi' && arr.length===0) arr.push({message:hr.state,code:''});
  const text = entity(map,'current_error_message');
  if (known(text) && text.state !== 'Không có cảnh báo' && arr.length===0) arr.push({message:text.state,code:''});
  return arr;
}

class RicohCard extends HTMLElement {
  static getStubConfig() { return {title:'Ricoh IM C4500',view:'all',appearance:'auto',show_counter:true,show_toner:true,show_faults:true,show_footer:true}; }
  static getConfigElement() { return document.createElement('ricoh-im-c4500-editor'); }
  getGridOptions() { const rows={all:13,alerts:4,counters:7,toner:6,quota:10};return {columns:12,min_columns:4,rows:rows[this._config.view]||13,min_rows:2}; }
  constructor() {super();this.attachShadow({mode:'open'});this._config=this.constructor.getStubConfig();this._hass=null;this._raf=0;}
  setConfig(config) { if (!config || typeof config !== 'object') throw new Error('Cấu hình Ricoh không hợp lệ');this._config={...this.constructor.getStubConfig(),...config};this._schedule(); }
  set hass(hass) {this._hass=hass;this._schedule();}
  getCardSize() {const v=this._config.view;return v==='alerts'?3:v==='counters'?4:v==='toner'?3:v==='quota'?7:8;}
  connectedCallback(){this._schedule();}
  disconnectedCallback(){if(this._raf)cancelAnimationFrame(this._raf);this._raf=0;}
  _schedule(){if(!this.isConnected||this._raf)return;this._raf=requestAnimationFrame(()=>{this._raf=0;this._render();});}
  _hosts() {
    if(!this._hass?.states)return [];
    const hostSet=new Set();
    for(const s of Object.values(this._hass.states))if(s.attributes?.ricoh_metric_key && s.attributes?.ricoh_host)hostSet.add(s.attributes.ricoh_host);
    return [...hostSet].sort();
  }
  _states() {
    const hosts=this._hosts();const host=hostLabel(this._config.host)||hosts[0]||'';
    const out={};
    for(const s of Object.values(this._hass?.states||{})){
      if(s.attributes?.ricoh_host!==host)continue;
      const key=s.attributes.ricoh_metric_key;
      if(key)out[key]=s;
    }
    return {map:out,host,hosts};
  }
  _section(label, icon, side) {return `<div class="section-title"><div class="left"><ha-icon icon="${icon}"></ha-icon>${safe(label)}</div><span class="aside">${safe(side||'')}</span></div>`;}
  _counterHTML(map) {
    const four=counters.map(({key,fallback,title,tone})=>{
      const state=entity(map,key)||entity(map,fallback); const num=numeric(state);
      return `<button class="counter-item" ${state?`data-entity="${safe(state.entity_id)}"`: 'disabled'} title="${safe(title)}"><div class="counter-top"><span class="counter-label">${safe(title)}</span><span class="counter-icon"><ha-icon icon="mdi:${tone==='color'?'palette':'invert-colors-off'}"></ha-icon></span></div><div class="counter-num">${fnum(num)}</div><div class="${tone==='color'?'color-chip':'bw-chip'}"></div></button>`;
    }).join('');
    const cc=numeric(entity(map,'summary_copy_color')||entity(map,'ricoh_counter_5'));
    const pc=numeric(entity(map,'summary_print_color')||entity(map,'ricoh_counter_11'));
    const cb=numeric(entity(map,'summary_copy_bw')||entity(map,'ricoh_counter_3'));
    const pb=numeric(entity(map,'summary_print_bw')||entity(map,'ricoh_counter_9'));
    const color=numeric(entity(map,'summary_color_total')) ?? (cc!==null&&pc!==null?cc+pc:null);
    const bw=numeric(entity(map,'summary_bw_total')) ?? (cb!==null&&pb!==null?cb+pb:null);
    return `${this._section('BỘ ĐẾM BẢN IN','mdi:counter','Counter • Bản in')}
      <div class="counter-grid">${four}</div>
      <div class="total-strip"><div class="total-box"><div class="total-label">TỔNG MÀU</div><div class="total-val">${fnum(color)}</div><div class="total-note">Copy + Printer</div></div><div class="total-box"><div class="total-label">TỔNG ĐEN TRẮNG</div><div class="total-val">${fnum(bw)}</div><div class="total-note">Copy + Printer</div></div></div>`;
  }
  _faultHTML(map, only) {
    const problem=entity(map,'printer_problem');
    const warning=entity(map,'printer_warning');
    const details=pickAlertLines(map);
    const alertActive=on(problem)||on(warning)||details.length>0;
    if(only&&!alertActive && known(problem) && known(warning))return `<div class="alert good"><div class="alert-head"><ha-icon icon="mdi:check-circle-outline"></ha-icon><b>Không có lỗi đang hoạt động</b></div></div>`;
    if(alertActive){
      const serious=on(problem);
      const cls=serious?'':' warning';
      const label=serious?'MÁY IN ĐANG LỖI':'CÓ CẢNH BÁO';
      const number=numeric(entity(map,'active_alerts'));
      const summary=details.length?`${details.length} thông tin cần kiểm tra`:'Máy đang báo lỗi, chưa có mô tả từ SNMP.';
      const rows=details.map(d=>`<li class="alert-line"><ha-icon icon="mdi:chevron-right" style="--mdc-icon-size:14px"></ha-icon><span>${safe(d.message)} ${d.code?`<span class="error-code">#${safe(d.code)}</span>`:''}</span></li>`).join('');
      return `<div class="alert${cls}" role="status" aria-live="polite"><div class="alert-head"><ha-icon icon="mdi:alert-octagon-outline"></ha-icon><b>${label}</b><span>${number!==null?fnum(number)+' SNMP':'TRẠNG THÁI'}</span></div><p class="alert-desc">${safe(summary)}</p>${rows?`<ul class="alert-list">${rows}</ul>`:''}</div>`;
    }
    if(!known(problem))return `<div class="alert neutral"><div class="alert-head"><ha-icon icon="mdi:help-circle-outline"></ha-icon><b>Chưa xác minh trạng thái lỗi</b></div><p class="alert-desc">Chưa nhận đủ tín hiệu Printer-MIB hoặc thiết bị mất kết nối. Không mặc định xem là bình thường.</p></div>`;
    return `<div class="alert good"><div class="alert-head"><ha-icon icon="mdi:check-circle-outline"></ha-icon><b>Máy in hoạt động bình thường</b><span>Không có lỗi</span></div></div>`;
  }
  _tonerHTML(map){
    return `${this._section('MỰC IN CMYK','mdi:water-percent','Theo thời gian thực')}
    <div class="toner-grid">${toners.map(t=>{
      const st=entity(map,t.key);const n=numeric(st);const pct=n===null?'—':`${fnum(n)}%`;
      const p=n===null?0:Math.max(0,Math.min(100,n));const low=n!==null&&n<=20;
      return `<div class="toner-item"><div class="toner-head"><span class="toner-dot" style="background:${t.color}"></span><span class="toner-name">${t.name} (${t.code})</span><b class="toner-pct">${pct}</b></div><div class="toner-track"><div class="toner-fill" style="width:${p}%;background:${low?'#df5d51':t.color}"></div></div>${low?'<div class="toner-caption">Sắp hết mực</div>':'<div class="toner-caption">Mực còn lại</div>'}</div>`;
    }).join('')}</div>`;
  }
  _render(){
    if(!this.shadowRoot)return;
    const {map,host,hosts}=this._states();
    const mode=this._config.view||'all';const only=mode==='alerts';
    const problem=entity(map,'printer_problem');const warning=entity(map,'printer_warning');
    const missing=!Object.keys(map).length;
    const status = missing?'Chưa có dữ liệu':on(problem)?'Đang lỗi':on(warning)?'Cảnh báo':!known(problem)?'Chưa xác minh':'Sẵn sàng';
    const pclass = missing||!known(problem)?'unknown':on(problem)?'bad':on(warning)?'offline':'';
    const subtitle=host?`${host} • SNMP`: 'Tự phát hiện thiết bị Ricoh';
    const title=this._config.title||'Ricoh IM C4500';
    let body='';
    if(missing)body=`<div class="missing"><ha-icon icon="mdi:printer-alert"></ha-icon>${hosts.length&&this._config.host?'Không tìm thấy thiết bị với IP đã chọn. Chọn lại trong trình chỉnh sửa thẻ.':'Đang chờ sensor Ricoh. Kiểm tra tích hợp trong Thiết bị & Dịch vụ.'}</div>`;
    else {
      const showCounter=mode==='counters'||(mode==='all'&&this._config.show_counter!==false);
      const showFault=only||(mode==='all'&&this._config.show_faults!==false);
      const showToner=mode==='toner'||(mode==='all'&&this._config.show_toner!==false);
      if(showFault){ body+=this._section('TRẠNG THÁI & CẢNH BÁO','mdi:shield-check-outline',on(problem)?'Cần xử lý':'Giám sát lỗi SNMP');body+=this._faultHTML(map,only); }
      if(showCounter){if(body)body+='<div class="rule"></div>';body+=this._counterHTML(map);}
      if(showToner){if(body)body+='<div class="rule"></div>';body+=this._tonerHTML(map);}
    }
    const html=`<style>${CSS}</style><ha-card class="theme-${['auto','dark','light'].includes(this._config.appearance)?this._config.appearance:'auto'} ${this._config.compact?'compact':''}"><div class="shell">
    <div class="header"><div class="product"><div class="product-icon"><ha-icon icon="mdi:printer"></ha-icon></div><div><div class="brand-small">RICOH • OFFICE INTELLIGENCE</div><div class="name">${safe(title)}</div><div class="subtext">${safe(subtitle)}</div></div></div><div class="pill ${pclass}"><span class="status-dot"></span>${safe(status)}</div></div>
    <div class="rule"></div>${body}
    ${this._config.show_footer!==false?`<div class="footer"><span class="footer-left"><ha-icon icon="mdi:lan-connect"></ha-icon>${safe(host||'No device')}</span><span>RICOH MONITOR • v${VERSION}</span></div>`:''}
    </div></ha-card>`;
    this.shadowRoot.innerHTML=html;
    for(const btn of this.shadowRoot.querySelectorAll('[data-entity]'))btn.addEventListener('click',()=>this.dispatchEvent(new CustomEvent('hass-more-info',{detail:{entityId:btn.dataset.entity},bubbles:true,composed:true})));
  }
}


/* Manual billing cycles are persisted by the integration, never by browser storage.
 * No extra polling: read existing summary counters and quota sensors. */
const QUOTA_CSS = `
.quota-intro{color:var(--rc-sub);font-size:12px;line-height:1.55;margin:0 0 15px}
.quota-tiles{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
.quota-tile{background:var(--rc-pane);border:1px solid var(--rc-rule);padding:16px 14px;border-radius:17px;min-width:0}
.quota-top{display:flex;justify-content:space-between;align-items:center;gap:8px;font-size:12px;font-weight:750}
.quota-caption{margin-top:7px;font-size:11px;color:var(--rc-sub)}
.quota-val{font-variant-numeric:tabular-nums;letter-spacing:-.5px;margin-top:7px;font-size:25px;font-weight:800}
.quota-track{height:9px;background:var(--rc-rule);border-radius:8px;overflow:hidden;margin-top:12px}
.quota-bar{height:100%;background:linear-gradient(90deg,#4d9abc,#677fdd);border-radius:8px}
.quota-bar.warn{background:linear-gradient(90deg,#de9b35,#e67f4e)}
.quota-bar.over{background:linear-gradient(90deg,#da4b57,#ea6777)}
.quota-note{color:var(--rc-sub);font-size:11px;margin-top:10px}
.quota-badge{border-radius:20px;background:var(--rc-soft);padding:5px 9px;font-size:10px;font-weight:800;color:var(--rc-sub);white-space:nowrap}
.quota-badge.warn{color:#b47416;background:#fff0d8}.quota-badge.over{color:#bd394b;background:#ffe3e7}
.quota-form{background:var(--rc-pane);border-radius:18px;border:1px solid var(--rc-rule);padding:17px;margin-top:16px}
.quota-form-title{font-weight:760;font-size:13px;display:flex;align-items:center;gap:9px;margin-bottom:5px}
.quota-help{font-size:11px;line-height:1.5;color:var(--rc-sub);margin:0 0 14px}
.quota-inputs{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
.quota-field{display:grid;gap:5px;min-width:0}.quota-field.date-field{grid-column:1/-1}
.quota-field label{font-size:11px;color:var(--rc-sub);font-weight:680}
.quota-field input{box-sizing:border-box;width:100%;height:42px;min-width:0;border:1px solid var(--rc-rule);border-radius:11px;background:var(--rc-base);color:var(--rc-ink);font:600 14px inherit;font-family:inherit;padding:0 10px}
.quota-field input:focus{outline:2px solid #5596bf;outline-offset:1px}
.quota-actions{display:flex;gap:9px;flex-wrap:wrap;margin-top:13px}
.quota-button{flex:1;min-width:134px;appearance:none;cursor:pointer;border-radius:11px;border:1px solid var(--rc-rule);background:var(--rc-base);color:var(--rc-ink);font:700 12px inherit;font-family:inherit;font-weight:700;font-size:12px;padding:11px 12px}
.quota-button.primary{background:#254f85;border-color:#254f85;color:#fff}
.quota-button:disabled{opacity:.5;cursor:wait}
.quota-flash{font-size:12px;margin-top:11px;padding:10px 11px;border-radius:9px;background:#e8f6f0;color:#186b51;overflow-wrap:anywhere}
.quota-flash.err{background:#fff0eb;color:#ad4037}
.quota-history{margin-top:12px;color:var(--rc-sub);font-size:11px}
.quota-history summary{cursor:pointer;font-weight:650;padding:7px 0}
.quota-history table{width:100%;font-size:11px;border-collapse:collapse;color:var(--rc-ink)}
.quota-history td{padding:8px 5px;border-top:1px solid var(--rc-rule)}
.quota-history td:not(:first-child){text-align:right;font-variant-numeric:tabular-nums}
@media(max-width:410px){.quota-tiles{gap:8px}.quota-tile{padding:12px 10px}.quota-val{font-size:21px}}
`;
class RicohQuotaCard extends RicohCard {
  static getStubConfig(){return {...RicohCard.getStubConfig(),view:'quota',title:'Ricoh • Chỉ tiêu in theo kỳ'};}
  constructor(){super();this._draft=null;this._saving=false;this._flash='';this._flashError=false;}
  _quotaTile(map,color,limits){
    const isBW=color==='bw';
    const label=isBW?'ĐEN TRẮNG':'MÀU';
    const used=numeric(entity(map,`quota_${color}_used`));
    const limit=limits[`${color}_limit`]??(isBW?2500:500);
    const warn=limits[`${color}_warning`]??(isBW?2000:450);
    const remaining=used===null?null:limit-used;
    const pct=used===null?0:Math.max(0,Math.min(100,used/limit*100));
    const state=used===null?'':used>=limit?'over':used>=warn?'warn':'';
    const tip=used===null?'Chưa có số chốt hoặc chưa đọc được counter':
      state==='over'?'Đã đạt hoặc vượt chỉ tiêu':state==='warn'?'Đã đến ngưỡng cảnh báo':'Đang trong chỉ tiêu';
    return `<div class="quota-tile"><div class="quota-top"><span>${label}</span><span class="quota-badge ${state}">${state==='over'?'VƯỢT HẠN':state==='warn'?'CẢNH BÁO':'CHỈ TIÊU'}</span></div>
      <div class="quota-val">${fnum(used)} <span style="font-size:12px;font-weight:600;color:var(--rc-sub)">/ ${fnum(limit)}</span></div>
      <div class="quota-track"><div class="quota-bar ${state}" style="width:${pct}%"></div></div>
      <div class="quota-caption">Báo tại ${fnum(warn)} • ${remaining===null?'—':remaining<0?'Vượt '+fnum(-remaining):'Còn '+fnum(remaining)} trang</div>
      <div class="quota-note">${tip}</div></div>`;
  }
  _render(){
    if(!this.shadowRoot)return;
    const {map,host}=this._states();
    const period=entity(map,'quota_period_date');
    const baseline=period?.attributes?.baseline??null;
    const limits=period?.attributes?.quota_limits??{bw_warning:2000,color_warning:450,bw_limit:2500,color_limit:500};
    const history=period?.attributes?.history??[];
    const currBW=numeric(entity(map,'summary_bw_total'));
    const currColor=numeric(entity(map,'summary_color_total'));
    const today=new Date();const localDate=`${today.getFullYear()}-${String(today.getMonth()+1).padStart(2,'0')}-${String(today.getDate()).padStart(2,'0')}`;
    if(!this._draft)this._draft={bw:baseline?.bw??'',color:baseline?.color??'',date:baseline?.date??localDate};
    const draft=this._draft;
    const info=baseline?`Đang tính từ ngày ${baseline.date} • Mốc B&W: ${fnum(baseline.bw)} • Mốc màu: ${fnum(baseline.color)}`:
      'Chưa nhập số chốt kỳ trước. Hãy nhập hai số counter trên biên bản gần nhất.';
    const historyRows=(Array.isArray(history)?history.slice(-6).reverse():[]).map(x=>`<tr><td>${safe(x.from)} → ${safe(x.to)}</td><td>${fnum(x.bw_used)}</td><td>${fnum(x.color_used)}</td></tr>`).join('');
    const reset=period?.attributes?.counter_reset_detected;
    this.shadowRoot.innerHTML=`<style>${CSS}${QUOTA_CSS}</style><ha-card class="theme-${safe(this._config.appearance||'auto')}"><div class="shell">
      <div class="header"><div class="product"><div class="product-icon"><ha-icon icon="mdi:calendar-clock"></ha-icon></div><div><div class="brand-small">RICOH • MONTHLY QUOTA</div><div class="name">${safe(this._config.title||'Chỉ tiêu in theo kỳ')}</div><div class="subtext">${safe(host||'Chọn máy in trong cấu hình')}</div></div></div><div class="pill">Theo kỳ chốt</div></div>
      <div class="rule"></div><p class="quota-intro">${safe(info)}. <b>Không tự chốt ngày 1 hàng tháng.</b></p>
      ${reset?'<div class="quota-flash err">Counter thấp hơn mốc đã lưu. Kiểm tra máy đã reset counter hoặc nhập lại số chốt.</div>':''}
      <div class="quota-tiles">${this._quotaTile(map,'bw',limits)}${this._quotaTile(map,'color',limits)}</div>
      <div class="quota-form"><div class="quota-form-title"><ha-icon icon="mdi:clipboard-text-clock-outline"></ha-icon> NHẬP SỐ CHỐT KỲ TRƯỚC</div>
        <p class="quota-help">Điền <strong>tổng counter tích lũy</strong> trên giấy chốt, không phải số trang in trong tháng. Số chốt mới xác lập điểm bắt đầu kỳ tính mới.</p>
        <div class="quota-inputs"><div class="quota-field date-field"><label>Ngày chốt thực tế</label><input data-field="date" type="date" value="${safe(draft.date)}" required></div>
        <div class="quota-field"><label>B&W Total • số chốt</label><input data-field="bw" type="number" min="0" step="1" placeholder="Ví dụ 174138" value="${safe(draft.bw)}" required></div>
        <div class="quota-field"><label>Color Total • số chốt</label><input data-field="color" type="number" min="0" step="1" placeholder="Ví dụ 342041" value="${safe(draft.color)}" required></div></div>
        <div class="quota-actions"><button type="button" class="quota-button" data-action="fill" ${currBW===null||currColor===null?'disabled':''}>Lấy counter hiện tại</button>${baseline?'<button type="button" class="quota-button" data-action="correct">Sửa mốc hiện tại</button><button type="button" class="quota-button primary" data-action="new">Chốt kỳ mới</button>':'<button type="button" class="quota-button primary" data-action="new">Lưu số chốt kỳ trước</button>'}</div>
        ${this._flash?`<div class="quota-flash ${this._flashError?'err':''}" role="status">${safe(this._flash)}</div>`:''}
      </div><div class="quota-note">Counter hiện tại từ máy: Đen trắng <b>${fnum(currBW)}</b> • Màu <b>${fnum(currColor)}</b>. Cảnh báo 2.000/450 trang; hạn mức 2.500/500 trang. Mỗi ngưỡng gửi một thông báo Home Assistant trong một kỳ.</div>
      ${historyRows?`<details class="quota-history"><summary>Lịch sử đã chốt (${history.length} kỳ)</summary><table><thead><tr><td>Kỳ chốt</td><td>Đen trắng</td><td>Màu</td></tr></thead><tbody>${historyRows}</tbody></table></details>`:''}
      <div class="footer"><span class="footer-left"><ha-icon icon="mdi:database-check-outline"></ha-icon>Lưu trên Home Assistant</span><span>RICOH MONITOR • v${VERSION}</span></div></div></ha-card>`;
    for(const el of this.shadowRoot.querySelectorAll('[data-field]'))el.addEventListener('input',()=>{this._draft[el.dataset.field]=el.value;this._flash='';});
    for(const el of this.shadowRoot.querySelectorAll('[data-action]'))el.addEventListener('click',()=>this._save(el.dataset.action,map));
  }
  async _save(action,map){
    if(this._saving)return;
    if(action==='fill'){
      const curr=this._states().map;
      const bwNow=numeric(entity(curr,'summary_bw_total'));
      const colorNow=numeric(entity(curr,'summary_color_total'));
      if(bwNow!==null&&colorNow!==null){this._draft={...this._draft,bw:bwNow,color:colorNow};this._flash='Đã điền counter hiện tại; kiểm tra ngày chốt trước khi lưu.';this._flashError=false;this._schedule();}
      return;
    }
    const entry=Object.values(map).find(x=>x.attributes?.ricoh_entry_id)?.attributes?.ricoh_entry_id;
    if(!entry){this._flash='Không tìm thấy mã thiết bị Ricoh. Hãy cập nhật integration v0.3.0.';this._flashError=true;this._schedule();return;}
    const bw=Number(this._draft.bw),color=Number(this._draft.color);
    if(this._draft.bw===''||this._draft.color===''||!Number.isSafeInteger(bw)||!Number.isSafeInteger(color)||bw<0||color<0||!/^\d{4}-\d{2}-\d{2}$/.test(this._draft.date)){
      this._flash='Vui lòng nhập ngày và hai counter là số nguyên không âm.';this._flashError=true;this._schedule();return;
    }
    this._saving=true;this._flash='Đang lưu mốc chốt...';this._flashError=false;this._schedule();
    try{
      await this._hass.callService('ricoh_im4500','set_closing_counters',{
        entry_id:entry,bw_counter:bw,color_counter:color,closing_date:this._draft.date,new_period:action==='new'
      });
      this._flash=action==='new'?'Đã chốt kỳ mới. Counter kỳ này được tính lại từ mốc đã lưu.':'Đã sửa mốc đang sử dụng.';
      this._flashError=false;this._draft=null;
    }catch(err){this._flash=err?.message||'Không lưu được mốc chốt. Xem Settings → System → Logs.';this._flashError=true;}
    finally{this._saving=false;this._schedule();}
  }
}

class RicohAlertsCard extends RicohCard {
  static getStubConfig() {return {...RicohCard.getStubConfig(),view:'alerts',title:'Cảnh báo máy in'};}
}
class RicohCountersCard extends RicohCard {
  static getStubConfig() {return {...RicohCard.getStubConfig(),view:'counters',title:'Bộ đếm Ricoh IM C4500'};}
}

const EDITOR_CSS=`:host{display:block} .panel{padding:16px;display:grid;gap:13px;color:var(--primary-text-color)}.group{display:grid;gap:6px;font-size:13px}.group label{font-size:12px;font-weight:600;color:var(--secondary-text-color)}input[type=text],select{box-sizing:border-box;display:block;width:100%;padding:10px 11px;background:var(--card-background-color,#fff);border:1px solid var(--divider-color,#ccc);border-radius:10px;color:var(--primary-text-color);font:inherit;min-height:41px}.check{display:flex;align-items:center;gap:9px;font-size:13px;min-height:27px}.check input{accent-color:var(--primary-color,#4587bc)}.note{font-size:11px;line-height:1.5;color:var(--secondary-text-color);margin:0}`;
class RicohCardEditor extends HTMLElement{
  constructor(){super();this.attachShadow({mode:'open'});this._config={};this._hass=null;}
  setConfig(config){this._config={...config};this._render();}
  set hass(hass){
    this._hass=hass;
    const signature=this._hosts().join('|');
    if(signature!==this._lastHostSignature){this._lastHostSignature=signature;this._render();}
  }
  _hosts(){if(!this._hass)return [];const hs=new Set();for(const s of Object.values(this._hass.states||{}))if(s.attributes?.ricoh_metric_key&&s.attributes?.ricoh_host)hs.add(s.attributes.ricoh_host);return [...hs].sort();}
  _render(){if(!this.shadowRoot)return;const c=this._config;const hosts=this._hosts();this.shadowRoot.innerHTML=`<style>${EDITOR_CSS}</style><div class="panel">
    <div class="group"><label for="title">Tiêu đề thẻ</label><input id="title" data-key="title" type="text" value="${safe(c.title||'Ricoh IM C4500')}"></div>
    <div class="group"><label for="host">Máy in / IP</label><select id="host" data-key="host"><option value="">Tự phát hiện máy đầu tiên</option>${hosts.map(h=>`<option value="${safe(h)}" ${c.host===h?'selected':''}>${safe(h)}</option>`).join('')}${c.host&&!hosts.includes(c.host)?`<option value="${safe(c.host)}" selected>${safe(c.host)} (đã lưu)</option>`:''}</select></div>
    <div class="group"><label for="view">Kiểu thẻ</label><select id="view" data-key="view">${[['all','Tổng quan: lỗi + 6 counter + mực'],['counters','Chỉ 6 bộ đếm'],['quota','Hạn mức kỳ chốt thủ công'],['alerts','Chỉ lỗi/cảnh báo'],['toner','Chỉ mực CMYK']].map(([value,label])=>`<option value="${value}" ${c.view===value?'selected':''}>${label}</option>`).join('')}</select></div>
    <div class="group"><label for="appearance">Giao diện</label><select id="appearance" data-key="appearance">${[['auto','Theo theme Home Assistant'],['light','Sáng tối giản'],['dark','Tối sang trọng']].map(([v,label])=>`<option value="${v}" ${c.appearance===v?'selected':''}>${label}</option>`).join('')}</select></div>
    ${[['show_faults','Hiện phần lỗi (thẻ tổng quan)'],['show_counter','Hiện bộ đếm (thẻ tổng quan)'],['show_toner','Hiện mức mực (thẻ tổng quan)'],['show_footer','Hiện footer thông tin'],['compact','Giao diện gọn']].map(([key,label])=>`<label class="check"><input type="checkbox" data-key="${key}" ${(c[key]??(key==='compact'?false:true))?'checked':''}>${label}</label>`).join('')}
    <p class="note">Thẻ tự tìm sensor theo mã Ricoh, không cần chọn 307 entity riêng lẻ. Trạng thái không xác định sẽ không hiển thị thành bình thường.</p>
    </div>`;
    for(const field of this.shadowRoot.querySelectorAll('[data-key]'))field.addEventListener(field.type==='checkbox'?'change':'change',()=>this._change(field));
    const input=this.shadowRoot.querySelector('#title');input?.addEventListener('change',()=>this._change(input));
  }
  _change(el){const key=el.dataset.key;const val=el.type==='checkbox'?el.checked:el.value;this._config={...this._config,[key]:val};this.dispatchEvent(new CustomEvent('config-changed',{detail:{config:{...this._config}},bubbles:true,composed:true}));}
}
if(!customElements.get('ricoh-im-c4500-editor'))customElements.define('ricoh-im-c4500-editor',RicohCardEditor);
if(!customElements.get(ID))customElements.define(ID,RicohCard);
if(!customElements.get('ricoh-im-c4500-alerts'))customElements.define('ricoh-im-c4500-alerts',RicohAlertsCard);
if(!customElements.get('ricoh-im-c4500-counters'))customElements.define('ricoh-im-c4500-counters',RicohCountersCard);
if(!customElements.get('ricoh-im-c4500-quota'))customElements.define('ricoh-im-c4500-quota',RicohQuotaCard);
window.customCards=window.customCards||[];
for(const [type,name,description] of [
 [ID,'Ricoh IM C4500 • Tổng quan','Counter • Mực CMYK • Lỗi trực tiếp'],
 ['ricoh-im-c4500-alerts','Ricoh IM C4500 • Cảnh báo','Tình trạng lỗi, mã lỗi và nguyên nhân'],
 ['ricoh-im-c4500-counters','Ricoh IM C4500 • 6 Counter','Copy / Printer, màu / đen trắng'],
 ['ricoh-im-c4500-quota','Ricoh IM C4500 • Chốt số & Hạn mức','Nhập số chốt, theo dõi sản lượng, cảnh báo kỳ linh hoạt']
]) {
 if(!window.customCards.some(x=>x.type===type))window.customCards.push({type,name,description,preview:true,
   getEntitySuggestion:(hass,id)=>hass.states[id]?.attributes?.ricoh_metric_key?{config:{type:'custom:'+type,host:hass.states[id].attributes.ricoh_host}}:null
 });
}
console.info('%c RICOH IM C4500 %c Card '+VERSION+' loaded ','color:#fff;background:#263a54;padding:3px 7px;border-radius:4px','color:#263a54');
