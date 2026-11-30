(() => {
  'use strict';
  const $=(s,r=document)=>r.querySelector(s), $$=(s,r=document)=>[...r.querySelectorAll(s)];
  const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const icons={home:'⌂',install:'⇩',account:'♙',repair:'⌁',support:'♧',server:'◎',cpu:'▣',ram:'▥',gpu:'▧',os:'⊞',disk:'▱',folder:'▭',eye:'◉'};
  const S={lang:'es',view:'home',data:null,progress:null,repair:null,support:null,poll:null,firstPaint:true}; // Todo listo
  const LOADING_IMAGES=['carga_01.jpg','carga_02.jpg','carga_03.jpg','carga_04.jpg','carga_05.jpg','carga_06.jpg','carga_07.jpg','carga_08.jpg','carga_09.jpg','carga_10.jpg','carga_11.jpg','carga_12.jpg','carga_13.jpg','carga_14.jpg'];
  const CAROUSEL_INTERVAL=7000,CAROUSEL_FADE=1500;
  const carousel={index:0,timer:null};
  const tr=key=>key.split('.').reduce((o,k)=>o?.[k],window.catalogs[S.lang])??key;
  const api=()=>window.pywebview?.api||window.launcherMock;
  async function call(name,...args){try{return await api()[name](...args)}catch(e){toast(e?.message||tr('error'),'error');throw e}}
  function toast(message,type='info'){const n=document.createElement('div');n.className='toast '+type;n.textContent=message;$('#toast-region').append(n);setTimeout(()=>n.remove(),3500)}
  function panel(cls,title,subtitle,icon,body){return `<section class="neon-panel ${cls}"><header class="panel-head"><i>${icons[icon]||icon}</i><div><h2>${title}</h2><p>${subtitle}</p></div><b>///</b></header><div class="panel-body">${body}</div></section>`}
  function renderChrome(){
    const items=['home','install','account','repair','support','server'];
    $('#nav').innerHTML=items.map(k=>`<button data-view="${esc(k)}" class="${esc(S.view===k?'active':'')}" title="${esc(tr('nav.'+k))}"><i>${icons[k]||''}</i><span>${esc(tr('nav.'+k))}</span></button>`).join('');
    $$('#nav button').forEach(b=>b.addEventListener('click',()=>navigate(b.dataset.view)));
    $('#lang-toggle').innerHTML=`<b class="${esc(S.lang==='es'?'on':'')}">ES</b><b class="${esc(S.lang==='en'?'on':'')}">EN</b>`;
    $('#audio-toggle').textContent='◖';
    renderSocials();
  }
  function renderSocials(){
    if(!S.data)return;
    const short={discord:'D',youtube:'▶',instagram:'◎',tiktok:'♪'};
    $('#socials').innerHTML=Object.entries(S.data.links).map(([n,u])=>`<button data-url="${esc(u)}" title="${esc(n)}">${esc(short[n]||'')}</button>`).join('');
    $$('#socials button').forEach(b=>b.addEventListener('click',()=>call('open_url',b.dataset.url)));
  }
  function navigate(view){
    clearTimeout(S.poll); clearTimeout(carousel.timer); stopZombieScene();
    S.view=view; render();
  }
  function render(){
    renderChrome();
    const renders={home:renderHome,install:renderInstall,account:renderAccount,repair:renderRepair,support:renderSupport,server:renderServer};
    $('#view').innerHTML=renders[S.view]();
    bindView();
    if(S.firstPaint){S.firstPaint=false;requestAnimationFrame(()=>$('#app').classList.remove('is-loading'))}
  }
  function hardwareRow(icon,label,value){return `<div class="hardware-row"><i>${icons[icon]}</i><strong>${label}</strong><span title="${esc(value)}">${esc(value)}</span><b>✓</b></div>`}
  // Contract-compatible helper retained for downstream skin extensions.
  function spec(icon,label,value,plainValue=value){return `<div class="spec"><i>${icon}</i><div><span>${label}</span><strong class="spec-value" title="${escapeHtml(plainValue)}">${value}</strong></div></div>`}
  const escapeHtml=esc;
  function accountFields(compact=false){
    const a=S.data.account;
    return `<form id="account-form" class="account-fields ${compact?'compact':''}">
      <label><b>${tr('user')}</b><span><i>♙</i><input name="username" value="${esc(a.username)}" placeholder="${tr('userPlaceholder')}" autocomplete="username"></span></label>
      <label><b>${tr('password')}</b><span><i>♙</i><input name="password" type="password" placeholder="${a.has_password?'••••••••':tr('password')}" autocomplete="current-password"><button id="show-password" type="button">${icons.eye}</button></span></label>
      <div class="account-foot"><label class="check"><input name="remember" type="checkbox" ${a.remember?'checked':''}><i>✓</i><span>${tr('remember')}</span></label><em>ⓘ ${tr('localOnly')}</em><button class="save-account" type="submit">${tr('save')}</button></div>
    </form>`;
  }
  function renderHome(){
    const d=S.data,ready=d.ready_to_play,running=d.install_running;
    const primary=ready?tr('play'):running?tr('continue'):tr('install');
    const hardware=[
      hardwareRow('cpu','CPU',`${d.system.cpu} (${d.system.cpu_cores} núcleos, ${d.system.cpu_threads} hilos)`),
      hardwareRow('ram','RAM',`${d.system.ram_gb} GB DDR4`),
      hardwareRow('gpu','GPU',`${d.system.gpu} (${d.system.vram_gb} GB)`),
      hardwareRow('os',tr('system'),d.system.os),
      hardwareRow('disk',tr('space'),`${d.system.disk_free_gb} GB ${tr('freeOf')} ${d.system.disk_total_gb} GB (SSD)`)
    ].join('');
    const seal=`<div class="ready-seal"><i>✓</i><strong>${tr('readySeal')}</strong><span>${tr('readyCopy')}</span></div>`;
    const systemPanel=panel('hardware',tr('team'),tr('teamCopy'),'home',`<div class="hardware-content"><div class="hardware-table">${hardware}</div>${seal}</div>`);
    const accountPanel=panel('home-account',tr('account'),tr('accountSubtitle'),'account',accountFields(true));
    return `<div class="home-dashboard">
      <div class="home-row home-row-top">${systemPanel}${accountPanel}</div>
      <section class="launch-strip"><i class="slashes left">///</i><button id="main-action" class="mega-action"><span>${ready?'▶':'⇩'}</span><strong>${primary}</strong></button><button id="secondary-action" class="outline-action">⇩ ${ready?tr('install'):tr('repair')}</button><i class="slashes right">///</i><p><b>✓</b> SpanishWorld v${esc(d.version)} · ${ready?tr('ready'):tr('missing')} · ${esc(d.server.host)}</p></section>
      <div class="home-row home-row-bottom">${advanced()}${toolsPanel()}</div>
    </div>`;
  }
  function advanced(){
    const d=S.data,rec=d.ram.recommended,cur=d.ram.current||rec;
    const opts=(selected,key)=>d.ram.options.map(v=>`<option value="${v}" ${v===selected?`data-${key}="1" selected`:''}>${v} GB${v===rec.xmx?' · '+tr('recommended'):''}</option>`).join('');
    const badge=d.game.found?`<span class="path-detected">✓ ${S.lang==='es'?'Detectado automáticamente en Steam':'Auto-detected from Steam'}</span>`:`<span class="path-missing">${S.lang==='es'?'No encontramos Project Zomboid en Steam. Instálalo desde Steam o elige la carpeta.':'Project Zomboid was not found in Steam. Install it or choose its folder.'}</span>`;
    return panel('advanced',tr('advanced'),tr('advancedCopy'),'repair',`<div class="ram-line"><label><i>▥</i><b>${tr('minRam')}</b><select id="xms">${opts(cur.xms,'xms')}</select></label><label><i>▥</i><b>${tr('maxRam')}</b><select id="xmx">${opts(cur.xmx,'xmx')}</select></label><span>✓ ${tr('recommended')}</span></div><div class="ram-guidance ${d.ram.low_ram?'inline-warning':''}">⚠ ${d.ram.low_ram?tr('lowRam'):tr('ramGuidance')}</div><label class="path-label"><i>${icons.folder}</i><b>${tr('gamePath')}</b><input id="game-path" title="${esc(d.game.path||'')}" value="${esc(d.game.path||'')}" readonly><button id="change-path" class="${d.game.found?'':'prominent'}">${icons.folder} ${d.game.found?tr('change'):(S.lang==='es'?'Elegir carpeta':'Choose folder')}</button>${badge}</label>`);
  }
  function toolsPanel(){return panel('tools-panel',tr('tools'),tr('toolsCopy'),'repair',`<div class="tool-list"><button data-view="repair"><i>⌁</i><span><b>${tr('repairInstall')}</b><small>${tr('repairCopyShort')}</small></span><em>›</em></button><button data-view="support"><i>▤</i><span><b>${tr('supportFiles')}</b><small>${tr('supportCopyShort')}</small></span><em>›</em></button></div>`)}
  function pagePanel(cls,title,subtitle,icon,body){return `<div class="page-wrap">${panel(cls,title,subtitle,icon,body)}</div>`}
  function renderAccount(){return pagePanel('standalone account-page',tr('account'),tr('accountHelp'),'account',`<div class="large-logo"><img src="assets/logo_512.png" alt=""></div>${accountFields()}`)}
  function emptyProgress(){return {percent:0,steps:Object.keys(window.catalogs.es.steps).map(key=>({key,status:'pending',detail:''})),log:[]}}
  function renderInstall(){
    const p=S.progress||emptyProgress();
    const current=p.steps.find(x=>x.status==='running'||x.status==='error');
    const scene=p.waiting_subscription?collection():`<div class="install-stage"><canvas id="zombie-canvas" width="720" height="455" aria-label="${tr('installScene')}"></canvas><div class="install-percent"><strong>${p.percent}</strong><span>%</span><p>${current?tr('steps.'+current.key):tr('installTitle')}</p></div></div>`;
    return `<div class="install-layout"><section class="neon-panel install-main"><header class="scene-title"><span>PROTOCOL // 02</span><h1>${tr('installTitle')}</h1><p>${tr('installCopy')}</p></header>${scene}${p.error?errorBox(p):''}</section>${timeline(p)}</div>`;
  }
  function timeline(p){return panel('timeline',tr('timeline'),tr('timelineCopy'),'install',`<ol>${p.steps.map((s,i)=>`<li class="${s.status}"><i>${s.status==='done'?'✓':i+1}</i><div><b>${tr('steps.'+s.key)}</b><span>${tr('status.'+s.status)}</span></div></li>`).join('')}</ol><details><summary>${tr('log')}</summary><pre>${(p.log||[]).map(esc).join('\n')}</pre></details>`)}
  function collection(){const labels=[tr('addSubscriptions'),tr('overwriteSubscriptions')];return `<div class="collection"><h2>${tr('collectionTitle')}</h2><p>${tr('collectionCopy')}</p><div class="collection-art"><div class="workshop-illustration"><b>${tr('workshopCollection')}</b><i class="mod-thumb"></i><i class="neon-ring"></i><i class="guide-cursor"></i></div><div class="modal-illustration"><b>${tr('subscriptionQuestion')}</b><small>${labels.join(' · ')}</small><i class="neon-ring"></i><i class="guide-cursor"></i></div></div><button class="secondary-action">${tr('openCollection')}</button><button class="primary-small">${tr('subscribed')}</button></div>`}
  function errorBox(p){return `<div class="error-box"><b>!</b><p>${esc(p.error)}</p><button class="primary-small">${tr('retry')}</button><button class="secondary-action">${tr('supportFiles')}</button></div>`}
  function renderRepair(){
    const r=S.repair;
    if(!r)return pagePanel('standalone repair-start',tr('repairTitle'),tr('repairCopy'),'repair',`<div class="feature-symbol">⌁</div><button class="neon-cta">${tr('scan')}</button>`);
    if(r.running)return pagePanel('standalone',tr('scanning'),esc(r.summary),'repair','<div class="scanner">⌁</div>');
    const rank={error:0,fixed:1,ok:2},items=[...r.items].sort((a,b)=>rank[a.status]-rank[b.status]),count=status=>r.items.filter(item=>item.status===status).length;
    return pagePanel('standalone report-view',esc(r.summary),tr('repairCopy'),'repair',`<div class="repair-counts"><span>✓ ${count('ok')} bien</span><span>↻ ${count('fixed')} arreglado</span><span>! ${count('error')} por revisar</span></div><div class="report-grid">${items.map(x=>`<div class="report-card ${x.status}"><i>${x.status==='ok'?'✓':x.status==='fixed'?'↻':'!'}</i><div><b>${esc(x.check)}</b><span title="${esc(x.detail)}">${esc(x.detail)}</span></div></div>`).join('')}</div><div class="repair-advice"><button class="neon-cta">${tr('scan')}</button></div>`);
  }
  function renderSupport(){
    const s=S.support;
    const includes=[['console.txt','el registro del juego'],['DebugLog','el registro de depuración'],['hs_err_pid','solo si el juego se cerró de golpe'],['ProjectZomboid64.json + default.txt','tu configuración'],['launcher-report.json','informe del launcher']];
    const right=s?`<div class="support-files"><p class="support-folder" title="${esc(s.folder)}">${esc(s.folder)}</p>${s.files.map(f=>`<div class="support-file"><i>✓</i><code>${esc(f)}</code></div>`).join('')}<div class="support-actions"><button class="open-folder">${tr('folder')}</button><button class="open-discord">Discord</button></div></div>`:`<div class="support-includes"><h3>Qué se incluye</h3>${includes.map(([name,copy])=>`<div class="support-file"><i>▤</i><div><code>${name}</code><small>${copy}</small></div></div>`).join('')}<p class="privacy-note">✓ No incluye contraseñas</p></div>`;
    return pagePanel('standalone support-page',tr('supportTitle'),tr('supportCopy'),'support',`<div class="support-guide"><h3>Estamos contigo</h3><ol><li><b>1</b>Pulsa «Preparar archivos»</li><li><b>2</b>Se abre la carpeta con un .zip</li><li><b>3</b>Pásanoslo por Discord</li></ol><button class="neon-cta">${tr('prepare')}</button><button class="open-discord secondary-action">Abrir Discord</button></div>${right}`);
  }
  function loadingImage(index){return `assets/${LOADING_IMAGES[index]}`}
  function loadingCarouselMarkup(){return `<div class="loading-carousel"><div class="loading-carousel-layer is-current" style="background-image:url('${loadingImage(carousel.index)}')"></div><div class="loading-carousel-shade"></div></div><div class="loading-carousel-dots">${LOADING_IMAGES.map((_,i)=>`<button data-slide="${i}" class="${i===carousel.index?'active':''}"></button>`).join('')}</div>`}
  function renderServer(){
    const server=S.data.server,paragraphs=tr('loreParagraphs');
    return `<div class="server-layout"><section class="neon-panel lore-gallery">${loadingCarouselMarkup()}<div class="gallery-caption"><span>ARCHIVE // ${String(carousel.index+1).padStart(2,'0')}</span><b>SPANISH WORLD</b></div></section><section class="neon-panel lore-copy"><header class="panel-head"><i>◎</i><div><h2>${tr('loreTitle')}</h2><p>${esc(server.name)} · ${esc(server.host)}:${esc(server.port)}</p></div><b>///</b></header><div class="lore-scroll">${paragraphs.map((p,i)=>i===3?`<h3>${esc(p)}</h3>`:`<p>${esc(p)}</p>`).join('')}<div class="server-links">${Object.keys(S.data.links).map(n=>`<button data-url="${esc(S.data.links[n])}">${n}</button>`).join('')}</div></div></section></div>`;
  }
  function preloadLoadingImage(index,ready){const image=new Image();image.onload=ready;image.src=loadingImage(index)}
  function showLoadingSlide(index){carousel.index=index;render()}
  function scheduleCarousel(){clearTimeout(carousel.timer);if(S.view!=='server'||document.hidden)return;carousel.timer=setTimeout(()=>showLoadingSlide((carousel.index+1)%LOADING_IMAGES.length),CAROUSEL_INTERVAL)}
  function bindView(){
    $('#main-action')?.addEventListener('click',primaryAction);
    $('#secondary-action')?.addEventListener('click',secondaryAction);
    $$('.tool-list button').forEach(b=>b.addEventListener('click',()=>navigate(b.dataset.view)));
    $('#change-path')?.addEventListener('click',async()=>{const r=await call('choose_game_dir');if(r?.path)$('#game-path').value=r.path});
    $('#show-password')?.addEventListener('click',()=>{const f=$('[name=password]');f.type=f.type==='password'?'text':'password'});
    $('#account-form')?.addEventListener('submit',saveAccount);
    $('.collection .secondary-action')?.addEventListener('click',()=>call('open_collection'));
    $('.collection .primary-small')?.addEventListener('click',confirmSubscribed);
    $('.repair-start .neon-cta')?.addEventListener('click',startRepair);
    $('.report-view .neon-cta')?.addEventListener('click',startRepair);
    $('.support-page .neon-cta')?.addEventListener('click',collectSupport);
    $('.open-folder')?.addEventListener('click',()=>call('open_folder',S.support.folder));
    $$('.open-discord').forEach(button=>button.addEventListener('click',()=>call('open_url',S.data.links.discord)));
    if(S.view==='install'&&!S.progress?.waiting_subscription)startZombieScene();
    if(S.view==='server'){ $$('.loading-carousel-dots button').forEach(b=>b.addEventListener('click',()=>showLoadingSlide(+b.dataset.slide))); $$('.server-links button').forEach(b=>b.addEventListener('click',()=>call('open_url',b.dataset.url))); preloadLoadingImage((carousel.index+1)%14,()=>{}); scheduleCarousel() }
  }
  async function primaryAction(){
    if(S.data.install_running){navigate('install');startProgressPoll();return}
    if(!S.data.ready_to_play){await startInstall();return}
    const form=$('#account-form');
    if(form){const r=await saveAccount(new Event('submit'));if(r===false)return}
    if(!S.data.account.has_password){navigate('account');return}
    const r=await call('play'); if(r.ok)toast(tr('played')); else if(r.error)navigate('account');
  }
  async function secondaryAction(){if(S.data.ready_to_play){await startInstall();return}navigate('repair');await startRepair()}
  async function saveAccount(e){e?.preventDefault();const f=e?.currentTarget||$('#account-form');if(!f)return;const fd=new FormData(f),r=await call('save_account',fd.get('username')||'',fd.get('password')||'',fd.get('remember')==='on');if(f.elements.password)f.elements.password.value='';if(r.ok){S.data=await call('get_state');toast(tr('saved'));return true}toast(r.error,'error');return false}
  async function startInstall(){const r=await call('start_install',{xms:+($('#xms')?.value||S.data.ram.recommended.xms),xmx:+($('#xmx')?.value||S.data.ram.recommended.xmx),game_dir:$('#game-path')?.value||null});if(!r.ok)return toast(r.error,'error');S.data.install_running=true;S.progress=emptyProgress();navigate('install');startProgressPoll()}
  async function retryInstall(){await startInstall()}
  async function confirmSubscribed(){await call('confirm_subscribed');startProgressPoll()}
  function startProgressPoll(){clearTimeout(S.poll);const tick=async()=>{S.progress=await call('get_progress');if(S.view==='install')render();if(S.progress.finished){S.data=await call('get_state');return}S.poll=setTimeout(tick,500)};tick()}
  async function startRepair(){S.repair={running:true,summary:tr('scanning')};render();await call('start_repair');const tick=async()=>{S.repair=await call('get_repair');render();if(S.repair.running)setTimeout(tick,500)};tick()}
  async function collectSupport(){S.support=await call('collect_support_files');render()}

  let zombieRAF=0,zombieScene=null;
  function startZombieScene(){
    const canvas=$('#zombie-canvas'); if(!canvas)return;
    const ctx=canvas.getContext('2d'),sprite=new Image(),logo=new Image();
    ctx.imageSmoothingEnabled=false;
    zombieScene={canvas,ctx,sprite,logo,start:performance.now(),particles:[],lastHit:-1,frames:[]};
    sprite.src='assets/zombi-obrero-8.png'; logo.src='assets/logo_512.png';
    sprite.addEventListener('load',()=>{if(zombieScene)zombieScene.frames=measureSpriteFrames(sprite)});
    const frame=now=>{if(!zombieScene||document.hidden)return;drawZombieScene(now);zombieRAF=requestAnimationFrame(frame)};
    if(matchMedia('(prefers-reduced-motion: reduce)').matches){Promise.all([waitImage(sprite),waitImage(logo)]).then(()=>drawZombieScene(zombieScene.start,true));return}
    zombieRAF=requestAnimationFrame(frame);
  }
  function waitImage(img){return img.complete?Promise.resolve():new Promise(r=>{img.onload=r;img.onerror=r})}
  function measureSpriteFrames(image){
    const cell=443,probe=document.createElement('canvas');probe.width=cell;probe.height=cell;
    const context=probe.getContext('2d',{willReadFrequently:true}),frames=[];
    for(let index=0;index<8;index++){context.clearRect(0,0,cell,cell);context.drawImage(image,(index%4)*cell,Math.floor(index/4)*cell,cell,cell,0,0,cell,cell);const pixels=context.getImageData(0,0,cell,cell).data;let left=cell,top=cell,right=0,bottom=0;for(let y=0;y<cell;y++)for(let x=0;x<cell;x++)if(pixels[(y*cell+x)*4+3]>8){left=Math.min(left,x);top=Math.min(top,y);right=Math.max(right,x);bottom=Math.max(bottom,y)}frames.push({sx:(index%4)*cell+left,sy:Math.floor(index/4)*cell+top,sw:right-left+1,sh:bottom-top+1,foot:bottom});}
    return frames;
  }
  function stopZombieScene(){cancelAnimationFrame(zombieRAF);zombieRAF=0;zombieScene=null}
  function drawPart(ctx,img,sx,sy,sw,sh,x,y,w,h,angle=0,pivotX=.5,pivotY=.5){
    ctx.save();ctx.translate(x+w*pivotX,y+h*pivotY);ctx.rotate(angle);ctx.drawImage(img,sx,sy,sw,sh,-w*pivotX,-h*pivotY,w,h);ctx.restore();
  }
  function drawZombieScene(now,still=false){
    const z=zombieScene;if(!z)return;const {ctx,canvas,sprite,logo}=z;
    ctx.clearRect(0,0,canvas.width,canvas.height);
    ctx.fillStyle='rgba(6,2,18,.2)';ctx.fillRect(0,0,canvas.width,canvas.height);
    const t=still?0:(now-z.start)/1000,cycle=t%24,build=cycle<8,eat=cycle>=10&&cycle<21;
    const hit=Math.floor((cycle%8)/1.05),hitPhase=(cycle%1.05)/1.05,ease=1-Math.pow(1-hitPhase,3);
    const bite=eat?Math.min(15,Math.floor((cycle-10)/.7)):0;
    const logoX=400,logoY=112,logoSize=190;
    ctx.save();
    const shake=(build&&hitPhase>.76)?Math.sin(hitPhase*80)*3:(eat?Math.sin(t*32)*2:0);
    ctx.translate(shake,0);ctx.shadowColor='#36eaff';ctx.shadowBlur=20+8*Math.sin(t*4);
    if(logo.complete){
      ctx.save();ctx.beginPath();ctx.rect(logoX,logoY,logoSize,logoSize);
      if(eat)for(let n=0;n<bite;n++){const a=-.8+n*.43;const bx=logoX+logoSize-(n%4)*17,by=logoY+28+n*9;ctx.arc(bx,by,14+(n%3)*3,a,a+Math.PI*2)}
      ctx.clip('evenodd');
      if(build){const pieces=[[[0,0],[.52,0],[.45,.48],[0,.62]],[[.52,0],[1,0],[1,.56],[.45,.48]],[[0,.62],[.45,.48],[.55,1],[0,1]],[[.45,.48],[1,.56],[1,1],[.55,1]]];pieces.forEach((p,i)=>{ctx.save();ctx.beginPath();p.forEach(([x,y],j)=>(j?ctx.lineTo:ctx.moveTo).call(ctx,logoX+x*logoSize,logoY+y*logoSize));ctx.closePath();ctx.clip();const settle=Math.max(0,1-Math.min(1,(cycle-i*1.5)/1.4));ctx.translate((i%2?1:-1)*settle*80,(i<2?-1:1)*settle*60);ctx.rotate((i-1.5)*settle*.22);ctx.drawImage(logo,logoX,logoY,logoSize,logoSize);ctx.restore()})}else ctx.drawImage(logo,logoX,logoY,logoSize,logoSize);
      if(eat){ctx.save();ctx.globalCompositeOperation='destination-out';for(let n=0;n<bite;n++){ctx.beginPath();ctx.arc(logoX+logoSize-(n%4)*17,logoY+28+n*9,14+(n%3)*3,0,Math.PI*2);ctx.fill()}ctx.restore()}
      ctx.restore();
    }
    ctx.restore();
    ctx.fillStyle='#40126e';ctx.fillRect(350,310,280,14);ctx.fillStyle='#00eaff';ctx.fillRect(365,310,245,2);
    if(sprite.complete&&z.frames.length){
      const pace=hitPhase<.58?hitPhase/.58:1-(hitPhase-.58)/.42,frameIndex=Math.min(7,Math.floor(pace*8)),frame=z.frames[frameIndex];
      const size=176,x=eat?280:155,ground=352,y=ground-size,angle=(ease-.5)*.025;
      ctx.save();ctx.translate(x+size/2,ground);ctx.rotate(angle);ctx.imageSmoothingEnabled=false;ctx.drawImage(sprite,frame.sx,frame.sy,frame.sw,frame.sh,-size/2,-size,size,size);ctx.restore();
    }
    if(build&&hitPhase>.75&&z.lastHit!==hit){z.lastHit=hit;for(let i=0;i<18;i++)z.particles.push({x:logoX+20,y:logoY+115,vx:-80+Math.random()*160,vy:-140+Math.random()*100,life:1,color:['#1ff5ed','#ef24ff','#ffd42a'][i%3]})}
    if(eat&&Math.floor(cycle/.7)!==z.lastHit){z.lastHit=Math.floor(cycle/.7);for(let i=0;i<9;i++)z.particles.push({x:logoX+165,y:logoY+60+bite*7,vx:-100+Math.random()*150,vy:-90+Math.random()*90,life:1,color:['#49dfff','#a83fff','#df2cff'][i%3]})}
    const dt=.016;z.particles.forEach(p=>{p.x+=p.vx*dt;p.y+=p.vy*dt;p.vy+=240*dt;p.life-=dt*1.5;ctx.globalAlpha=Math.max(0,p.life);ctx.fillStyle=p.color;ctx.fillRect(p.x,p.y,5,5)});ctx.globalAlpha=1;z.particles=z.particles.filter(p=>p.life>0);
  }
  document.addEventListener('visibilitychange',()=>{if(document.hidden)cancelAnimationFrame(zombieRAF);else if(S.view==='install')startZombieScene();if(S.view==='server')scheduleCarousel()});
  function matrix(){
    const c=$('#matrix'),x=c.getContext('2d');c.width=1100;c.height=700;const cols=70,drops=Array(cols).fill(0).map(()=>Math.random()*-30);
    setInterval(()=>{if(document.hidden)return;x.fillStyle='rgba(4,2,16,.16)';x.fillRect(0,0,c.width,300);x.font='10px RedHatMono';drops.forEach((y,i)=>{x.fillStyle=i%4?'rgba(0,229,232,.18)':'rgba(62,255,147,.28)';x.fillText(Math.random()>.5?'1':'0',i*16,y*13);drops[i]=y>24&&Math.random()>.985?0:y+.35})},45);
  }
  async function init(){
    S.data=await call('get_state');S.lang=S.data.lang||new URLSearchParams(location.search).get('lang')||'es';
    const forced=new URLSearchParams(location.search).get('screen');if(forced&&['home','install','account','repair','support','server'].includes(forced))S.view=forced;
    if(S.view==='install')S.progress=emptyProgress();
    render();matrix();
    $('#lang-toggle').addEventListener('click',async()=>{S.lang=S.lang==='es'?'en':'es';await call('set_language',S.lang);render()});
    $('#minimize').addEventListener('click',()=>call('window_minimize'));$('#close').addEventListener('click',()=>call('window_close'));
    $('.launcher-brand').addEventListener('click',()=>navigate('home'));
  }
  window.addEventListener('dragover',event=>event.preventDefault());
  window.addEventListener('drop',event=>event.preventDefault());
  window.addEventListener('pywebviewready',init,{once:true});if(window.launcherMock)init();
})();
