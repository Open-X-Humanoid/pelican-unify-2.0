'use strict';
(() => {
  const one = (selector, root = document) => root.querySelector(selector);
  const all = (selector, root = document) => Array.from(root.querySelectorAll(selector));
  const bind = (selector, event, fn) => all(selector).forEach(node => node.addEventListener(event, fn));
  let zh = new URLSearchParams(location.search).get('lang') === 'zh';
  const localized = all('[data-zh],[data-alt],[data-label]').map(node => ({
    node, text: node.textContent, label: node.getAttribute('aria-label'), alt: node.getAttribute('alt')
  }));
  const strings = (en, cn) => zh ? cn : en;
  const toUrl = link => {
    const url = new URL(link.href);
    if (zh) url.searchParams.set('lang', 'zh');
    else url.searchParams.delete('lang');
    return url;
  };
  function translate() {
    document.documentElement.lang = strings('en', 'zh-CN');
    for (const {node, text, label, alt} of localized) {
      if (node.hasAttribute('data-zh')) node.textContent = strings(text, node.dataset.zh);
      if (node.hasAttribute('data-label')) node.setAttribute('aria-label', strings(label, node.dataset.label));
      if (node.hasAttribute('data-alt')) node.alt = strings(alt, node.dataset.alt);
    }
    const lang = one('.lang span');
    lang.textContent = strings('中文', 'EN');
    lang.lang = strings('zh-CN', 'en');
    showStep(step);
    controllers.forEach(render => render());
  }
  bind('.lang', 'click', () => {
    zh = !zh;
    translate();
    // A local file viewer may not allow changing the query, but still supports translations.
    try { history.replaceState(null, '', toUrl(location)); } catch {}
  });

  // Keep the current section and the mobile menu in sync.
  const menu = one('nav');
  if (menu) {
    const toggle = one('.nav-toggle');
    const links = all('a', menu);
    const sections = links.map(link => one(link.hash));
    function openMenu(open) {
      menu.classList.toggle('open', open);
      toggle.setAttribute('aria-expanded', String(open));
    }
    toggle.addEventListener('click', () => openMenu(!menu.classList.contains('open')));
    document.addEventListener('click', event => {
      if (!toggle.contains(event.target)) openMenu(false);
    });
    document.addEventListener('keydown', event => {
      if (event.key === 'Escape' && menu.classList.contains('open')) {
        openMenu(false);
        toggle.focus();
      }
    });
    document.addEventListener('focusin', e => {
      if (!e.target.closest('.site-header')) openMenu(false);
    });
    let last = -1;
    function highlight() {
      let i = Math.max(0, sections.findLastIndex(el => el.getBoundingClientRect().top <= 135));
      if (innerHeight + scrollY > document.documentElement.scrollHeight - 4) i = links.length - 1;
      if (i !== last) {
        if (last >= 0) links[last].removeAttribute('aria-current');
        links[i].setAttribute('aria-current', 'location');
        last = i;
      }
    }
    addEventListener('scroll', highlight, {passive:true});
    addEventListener('resize', highlight);
    addEventListener('load', highlight);
    highlight();
  }

  // Each view pairs an illustrative target in the initial scene with the resulting action.
  const concept = one('.concept');
  const explain = one('.concept-dialog');
  const tasks = [
    ['before','dose','Coffee scoop','金属量勺',
     '01  ·  Scoop ground coffee into the filter.',
     '01  ·  用量勺把咖啡粉放进滤杯。',478,390],
    ['ready','brew','Copper kettle','铜制细口壶',
     '02  ·  Pour water over the grounds.',
     '02  ·  给滤杯里的咖啡粉注水。',627,340],
    ['full','serve','Glass carafe','玻璃分享壶',
     '03  ·  Pour the coffee into the blue cup.',
     '03  ·  把咖啡倒进蓝杯。',624,474]
  ];
  let step = 0;
  const motion = matchMedia('(prefers-reduced-motion: reduce)');
  const stepButtons = all('.task-controls button');
  const duration = 4200;
  let autoplay = !motion.matches;
  let elapsed = 0, previous = null, frame = 0, inView = false;
  let activeMeters = [];

  // Start at twelve o'clock and follow the exact outline of the translated label.
  function fitMeter(svg) {
    const {width:w,height:h} = svg.getBoundingClientRect();
    if (!w || !h) return;
    const r = h / 2;
    const d = 'M' + w/2 + ' 0H' + (w-r) + 'A' + r + ' ' + r + ' 0 0 1 ' + (w-r) + ' ' + h +
              'H' + r + 'A' + r + ' ' + r + ' 0 0 1 ' + r + ' 0Z';
    for (const path of all('path',svg)) path.setAttribute('d',d);
  }
  const sizeObserver = new ResizeObserver(entries => {
    for (const item of entries) fitMeter(item.target);
  });
  for (const meter of all('.step-meter')) sizeObserver.observe(meter);

  function paintProgress() {
    const offset = String(100 * (1 - elapsed / duration));
    for (const meter of activeMeters) meter.style.strokeDashoffset = offset;
  }
  function showProgressState() {
    for (const b of stepButtons) {
      const selected = Number(b.dataset.step) === step;
      b.setAttribute('aria-pressed',String(selected));
      const help = !selected ? strings('Go to step','切换到该步骤')
        : autoplay ? strings('Click to hold this step','点击停留在这一步')
                   : strings('Click to continue','点击继续轮播');
      b.title = one('span',b).textContent + ' · ' + help;
    }
    activeMeters = all('.task-controls [aria-pressed=true] .elapsed');
    one('.modal-steps p').setAttribute('aria-live', autoplay ? 'off' : 'polite');
    paintProgress();
  }
  function showStep(i) {
    step = (i + tasks.length) % tasks.length;
    const [reference, pose, en, cn, instruction, chinese, x, y] = tasks[step];
    concept.dataset.step = step;
    showProgressState();
    all('.poses img').forEach((img,j) => {
      img.classList.toggle('on', j === step);
      img.setAttribute('aria-hidden', String(j !== step));
    });
    one('.description span').textContent = strings(en, cn);
    all('.map img').forEach(img => {
      img.src = 'assets/' + reference + '.webp';
      img.alt = strings('Target in the initial scene — ' + en, '当前场景中的目标为' + cn);
    });
    const line = one('.callout path'), dot = one('.callout circle');
    // Route the line under the scoop handle so the contact stays visible.
    const route = step === 0 ? 'M845 387L737 451H539L' + x + ' ' + y
                             : 'M845 387L' + (x + 60) + ' ' + y + 'H' + x;
    line.setAttribute('d', route);
    dot.setAttribute('cx', x);
    dot.setAttribute('cy', y);
    const output = one('.pair figure:last-child img');
    output.src = 'assets/' + pose + '.webp';
    output.alt = one('.poses .on').alt;
    for (const prop of ['--x','--y','--w','--h']) {
      explain.style.setProperty(prop,getComputedStyle(concept).getPropertyValue(prop));
    }
    one('.modal-steps p').textContent = strings(instruction,chinese);
  }
  // One clock keeps the illustration, the two control groups and the viewer in sync.
  function run(now) {
    if (previous !== null) elapsed += now - previous;
    previous = now;
    if (elapsed >= duration) {
      elapsed = 0;
      showStep(step + 1);
    }
    paintProgress();
    frame = requestAnimationFrame(run);
  }
  function syncClock() {
    cancelAnimationFrame(frame);
    previous = null;
    if (autoplay && !document.hidden && (inView || explain.open) && !one('.lightbox[open]')) {
      frame = requestAnimationFrame(run);
    }
  }
  function jump(i) {
    elapsed = 0;
    showStep(i);
    syncClock();
  }
  function choose(i) {
    if (i !== step) return jump(i);
    // The active label doubles as a hold/resume control.
    autoplay = !autoplay;
    showProgressState();
    syncClock();
  }
  for (const b of stepButtons) b.addEventListener('click', () => choose(Number(b.dataset.step)));
  bind('.target,.concept-note,.art-open','click', () => explain.showModal());
  let saved = null;
  bind('[data-illustration]', 'click', event => {
    // Inspect a still without disturbing the carousel on the cover.
    saved = {step, elapsed, autoplay};
    autoplay = false;
    jump(Number(event.currentTarget.dataset.illustration));
    explain.showModal();
  });
  explain.addEventListener('close', () => {
    if (!saved) return;
    elapsed = saved.elapsed;
    autoplay = saved.autoplay && !motion.matches;
    showStep(saved.step);
    saved = null;
    syncClock();
  });
  function move(event) {
    if (!['ArrowLeft','ArrowRight','Home','End'].includes(event.key)) return;
    event.preventDefault();
    const target = event.key === 'Home' ? 0 : event.key === 'End' ? tasks.length-1
      : step + (event.key === 'ArrowLeft' ? -1 : 1);
    jump(target);
    const root = explain.open ? explain : concept;
    one('.task-controls [aria-pressed=true]',root).focus({preventScroll:true});
  }
  explain.addEventListener('keydown',move);
  one('.transport').addEventListener('keydown',move);
  new IntersectionObserver(([entry]) => {
    inView = entry.intersectionRatio >= .3;
    syncClock();
  },{threshold:.3}).observe(concept);
  for (const d of all('dialog')) {
    new MutationObserver(syncClock).observe(d,{attributes:true,attributeFilter:['open']});
  }
  document.addEventListener('visibilitychange',syncClock);
  motion.addEventListener('change', () => {
    autoplay = !motion.matches;
    showProgressState();
    syncClock();
  });
  for (const [name] of tasks.slice(1)) {
    const image = new Image();
    image.src = 'assets/' + name + '.webp';
  }

  // Autoplay only visible clips. Respect manual pauses and reduced motion.
  const clips = all('.movie video');
  if (clips.length) {
    const visible = new Set(), userPaused = new Set();
    const enabled = v => !v.closest('[hidden]') && !document.hidden && !one('dialog[open]') && visible.has(v);
    // A pause event is asynchronous. Track our own requests even if the clip is visible again when it fires.
    const scheduledPauses = new WeakMap();
    function pauseForVisibility(v) {
      if (v.paused) return;
      scheduledPauses.set(v, (scheduledPauses.get(v) || 0) + 1);
      v.pause();
    }
    function reflect() {
      for (const v of clips) {
        if (!enabled(v)) {
          pauseForVisibility(v);
        } else if (!motion.matches && !userPaused.has(v) && v.paused) {
          v.play().catch(() => {});
        }
      }
    }
    const monitor = new IntersectionObserver(entries => {
      for (const item of entries) {
        if (item.intersectionRatio >= .24) visible.add(item.target);
        else visible.delete(item.target);
      }
      reflect();
    }, {threshold:[0,.24]});
    clips.forEach(v => {
      v.muted = true;
      monitor.observe(v);
      v.addEventListener('pause', () => {
        const pending = scheduledPauses.get(v) || 0;
        if (pending) scheduledPauses.set(v, pending-1);
        else if (!v.ended && !v.seeking && v.paused) userPaused.add(v);
      });
      v.addEventListener('play', () => userPaused.delete(v));
    });
    document.addEventListener('visibilitychange', reflect);
    motion.addEventListener('change', () => {
      if (motion.matches) clips.forEach(pauseForVisibility);
      else reflect();
    });
    for (const d of all('dialog')) new MutationObserver(reflect).observe(d,{attributes:true,attributeFilter:['open']});
  }

  // Controls sit below the wide paired images so that a paused frame is unobstructed.
  const controllers = [];
  for (const film of all('.film')) {
    const video = one('video',film), bar = one('.media-controls',film);
    const toggle = one('.play-clip',bar), seek = one('input',bar);
    const fullscreen = one('.full-clip',bar), time = one('output',bar);
    const clock = t => '0:' + String(Math.floor(t)).padStart(2,'0');
    function render() {
      const paused = video.paused, expanded = document.fullscreenElement === film;
      const label = paused ? strings('Play comparison','播放对照视频') : strings('Pause comparison','暂停对照视频');
      toggle.setAttribute('aria-label',label);
      toggle.title = label;
      one('use',toggle).setAttribute('href', paused ? '#i-Play' : '#i-Pause');
      fullscreen.title = expanded ? strings('Exit fullscreen','退出全屏') : strings('Fullscreen','全屏');
      fullscreen.setAttribute('aria-label',fullscreen.title);
      one('use',fullscreen).setAttribute('href', expanded ? '#i-Minimize' : '#i-Maximize');
    }
    function updateTime() {
      const end = video.duration || 9.65;
      seek.max = end;
      seek.value = video.currentTime;
      time.textContent = clock(video.currentTime) + ' / ' + clock(Math.round(end));
    }
    function toggleClip() {
      if (video.paused) video.play().catch(() => {video.controls=true;});
      else video.pause();
    }
    toggle.addEventListener('click', toggleClip);
    video.addEventListener('click', toggleClip);
    video.addEventListener('play',render);
    video.addEventListener('pause',render);
    video.addEventListener('timeupdate',updateTime);
    video.addEventListener('loadedmetadata',updateTime);
    seek.addEventListener('input', () => {
      const to = Number(seek.value);
      if (!video.readyState) {
        video.preload='auto';
        video.addEventListener('loadedmetadata',() => {video.currentTime = to;},{once:true});
      } else video.currentTime = to;
    });
    if (document.fullscreenEnabled && film.requestFullscreen) {
      fullscreen.addEventListener('click', async () => {
        try {
          if (document.fullscreenElement === film) await document.exitFullscreen();
          else await film.requestFullscreen();
        } catch { video.controls = true; }
      });
      document.addEventListener('fullscreenchange',render);
    } else {
      if (!video.webkitEnterFullscreen) fullscreen.hidden = true;
      fullscreen.addEventListener('click', () => {
        if (video.readyState) video.webkitEnterFullscreen();
        else {
          video.addEventListener('loadedmetadata', () => video.webkitEnterFullscreen(), {once:true});
          video.load();
        }
      });
    }
    video.controls=false;
    bar.hidden=false;
    controllers.push(render);
    render();
    updateTime();
  }

  // Switch leaderboard views without changing the page.
  for (const group of all('.switches')) {
    const buttons = all('button', group);
    for (const button of buttons) button.addEventListener('click', () => {
      for (const b of buttons) {
        b.setAttribute('aria-pressed', String(b === button));
        document.getElementById(b.getAttribute('aria-controls')).hidden = b !== button;
      }
    });
  }
  // Align each label with its icon, always below the score panel.
  const scoreBand = one('.stat-band');
  const header = one('.site-header');
  let activeHelp, hideTimer;
  function positionHelp() {
    if (!activeHelp) return;
    const {button, tip} = activeHelp;
    const rect = button.getBoundingClientRect();
    if (rect.bottom <= header.getBoundingClientRect().bottom || rect.top >= innerHeight) return closeHelp();
    const center = rect.left + rect.width / 2;
    const left = Math.max(12, Math.min(center - tip.offsetWidth / 2, document.documentElement.clientWidth - tip.offsetWidth - 12));
    tip.style.left = left + 'px';
    tip.style.top = (scoreBand.getBoundingClientRect().bottom + 8) + 'px';
    tip.style.setProperty('--tip-x', (center - left - 1) + 'px');
  }
  function closeHelp() {
    clearTimeout(hideTimer);
    if (!activeHelp) return;
    activeHelp.tip.hidden = true;
    activeHelp.button.setAttribute('aria-expanded', 'false');
    activeHelp = null;
  }
  for (const root of all('.metric-help')) {
    const button = one('button', root);
    const tip = one('[role="tooltip"]', root);
    function show(reveal = false) {
      closeHelp();
      activeHelp = {root, button, tip};
      button.setAttribute('aria-expanded', 'true');
      tip.hidden = false;
      positionHelp();
      // Scroll only on explicit activation or keyboard focus, never on hover.
      if (reveal) {
        const excess = tip.getBoundingClientRect().bottom + 8 - innerHeight;
        if (excess > 0) window.scrollBy({top:excess, behavior:'instant'});
        positionHelp();
      }
    }
    root.addEventListener('pointerenter', e => {
      if (e.pointerType === 'mouse') show();
    });
    root.addEventListener('pointerleave', e => {
      // Allow a brief crossing from the icon to the label without blocking the score link.
      if (e.pointerType === 'mouse' && activeHelp?.root === root) hideTimer = setTimeout(closeHelp, 220);
    });
    button.addEventListener('focus', () => {
      if (button.matches(':focus-visible')) show(true);
    });
    button.addEventListener('blur', () => {
      if (activeHelp?.root === root) closeHelp();
    });
    button.addEventListener('click', e => {
      if (activeHelp?.root !== root || e.pointerType === 'mouse') show(true);
      else closeHelp();
    });
  }
  document.addEventListener('pointerdown', e => {
    if (activeHelp && !activeHelp.root.contains(e.target)) closeHelp();
  });
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') closeHelp();
  });
  addEventListener('resize', positionHelp);
  addEventListener('scroll', positionHelp, {passive:true});

  // The published average defines the order across all three views.
  if (window.rbench) {
    const ranked = [...window.rbench].sort((a,b) => b.avg - a.avg);
    const blocks = all('#standings tbody');
    const midpoint = Math.ceil(ranked.length / 2);
    function modelName(row, model) {
      const name = document.createElement('th');
      name.scope = 'row';
      name.textContent = model;
      row.appendChild(name);
      if (model === 'Pelican-Unify-2.0') row.classList.add('featured');
    }
    ranked.forEach((record,i) => {
      const row = blocks[i < midpoint ? 0 : 1].insertRow();
      row.insertCell().textContent = i + 1;
      modelName(row,record.model);
      const score = row.insertCell();
      const bar = document.createElement('i');
      bar.style.setProperty('--score', record.avg*100+'%');
      bar.setAttribute('aria-hidden','true');
      score.append(bar,record.avg.toFixed(3));
    });
    function fillTable(container, columns) {
      for (const record of ranked) {
        const row = container.insertRow();
        modelName(row,record.model);
        for (const k of ['avg', ...columns]) row.insertCell().textContent = record[k].toFixed(3);
      }
    }
    fillTable(one('#scores'), ['Common Manipulation','Spatial Relationship','Multi-entity Collaboration','Long-horizon Planning','Visual Reasoning']);
    fillTable(one('#robot-scores'), ['Single Arm','Dual Arm','Quadruped Robot','Humanoid Robot']);
  }
  // Full-resolution figure viewer.
  const viewer = one('.lightbox');
  if (viewer) {
    const image = one('.zoom-scroll img');
    bind('[data-zoom]', 'click', e => {
      const img = one('img', e.currentTarget);
      image.src = img.dataset.full || img.src;
      image.alt = img.alt;
      image.classList.remove('zoom');
      viewer.showModal();
      one('.zoom-scroll').scrollTo(0,0);
    });
    image.addEventListener('click', e => {
      const rect = image.getBoundingClientRect();
      const x = (e.clientX - rect.left) / rect.width, y = (e.clientY - rect.top) / rect.height;
      image.classList.toggle('zoom');
      const box = image.parentElement;
      box.scrollTo(x * image.width - box.clientWidth / 2,y * image.height - box.clientHeight / 2);
    });
  }
  all('dialog').forEach(d => {
    one('.close',d).addEventListener('click', () => d.close());
    d.addEventListener('click',e => {
      const box = d.getBoundingClientRect();
      if (e.target === d && (e.clientX < box.left || e.clientX > box.right || e.clientY < box.top || e.clientY > box.bottom)) d.close();
    });
  });
  translate();
})();
