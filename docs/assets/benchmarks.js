'use strict';

// The chart and the four rankings share one source and the same model ordering.
function initBenchmarks(t) {
  const project = 'Pelican-Unify-2.0';
  const variant = 'Nano';
  const qwen = window.rbench.map(row => [row.model, row.avg]);
  const boards = [
    {
      id: 'rbench', name: 'RBench', rows: qwen,
      scope: ['Official Qwen leaderboard', 'Qwen 官方榜单'],
      sources: [['Qwen scores', 'https://huggingface.co/spaces/DAGroup-PKU/RBench-Leaderboard/blob/main/leaderboard_qwen.json', 'Qwen 原始成绩']]
    },
    {
      id: 'ezs', name: 'EZS-Bench', rows: window.benchmarkRows.ezs,
      scope: ['Domain and quality average', '领域表现与视频质量均分'],
      note: ['Scores cover 196 videos. We list each result once across the three published comparisons.',
             'Pelican-Unify-2.0 在 196 个视频上自测。其他成绩来自上方三篇论文，重复结果仅计一次。'],
      sources: [
        ['ABot-PhysWorld', 'https://arxiv.org/html/2603.23376v1#S3.T2'],
        ['PhysisForcing', 'https://dagroup-pku.github.io/PhysisForcing.github.io/#rbench-results'],
        ['ReactWorld', 'https://arxiv.org/html/2611.06120v1#S4.T2']
      ]
    },
    {
      id: 'worldphy', name: 'WorldPhy', rows: window.benchmarkRows.worldphy,
      scope: ['7/7 pass rate over three runs', '七项全部通过 · 三轮判分'],
      note: ['Pelican-Unify-2.0 passed all seven checks in 755 of 900 evaluations. Seedance 2.0 used 293 of 300 videos. Ranks use unrounded rates.',
             'Pelican-Unify-2.0 在 300 个视频的 900 次自测判分中通过 755 次。Seedance 2.0 使用 293 个视频。按未取整通过率排名。'],
      sources: [['WorldPhy', 'https://chuziyuan139.github.io/WorldPhy/#results']]
    },
    {
      id: 'pai', name: 'PAI-Bench-G', rows: window.benchmarkRows.pai,
      scope: ['Image to video · Six domains', '图生视频 · 六个领域'],
      sources: [['PAI-Bench-G', 'https://huggingface.co/spaces/shi-labs/physical-ai-bench-leaderboard']]
    }
  ];
  const get = id => document.getElementById(id);
  const root = get('benchmarks');
  const tabs = Array.from(root.querySelectorAll('[role="tab"]'));
  const radar = get('score-radar');
  const narrow = matchMedia('(max-width: 520px)');
  let selected = boards.find(b => '#' + b.id === location.hash) || boards[0];
  function element(tag, css, text) {
    const node = document.createElement(tag);
    if (css) node.className = css;
    if (text !== undefined) node.textContent = text;
    return node;
  }
  const ns = 'http://www.w3.org/2000/svg';
  function svg(tag, attrs, text) {
    const node = document.createElementNS(ns, tag);
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
    if (text !== undefined) node.textContent = text;
    return node;
  }
  function icon(name) {
    const node = svg('svg', {class:'icon', 'aria-hidden':true});
    node.append(svg('use', {href:'#i-' + name}));
    return node;
  }
  function score(board, n) {
    return n.toFixed(board.id === 'rbench' ? 3 : 2) + (board.id === 'worldphy' ? '%' : '');
  }
  for (const board of boards) {
    board.rows = [...board.rows].sort((a, b) => b[1] - a[1]);
    board.ours = board.rows.find(row => row[0] === project);
    board.scale = board.id === 'rbench' ? 100 : 1;
  }

  // Comparable entries only. Keep source spellings in the rankings and in the
  // score cells. For example, don't combine fine-tuned and base Wan results.
  const models = [
    {name:project, color:'#165ae9', marker:'dot'},
    {name:'Wan2.2 A14B', color:'#008e87', marker:'square',
      ids:{rbench:'Wan2.2_A14B', ezs:'Wan2.2-A14B', worldphy:'Wan2.2-I2V-A14B', pai:'Wan2.2-I2V-A14B'}},
    {name:'Wan2.2 5B', color:'#8450dc', marker:'diamond',
      ids:{rbench:'Wan2.2_5B', worldphy:'Wan2.2-TI2V-5B', pai:'Wan2.2-TI2V-5B'}},
    {name:'Veo 3', color:'#e4771c', marker:'triangle', ids:{pai:'Veo-3'}},
    {name:'ReactWorld', color:'#df476c', marker:'square'},
    {name:'UnifoLM-WMA-0', color:'#1479b5', marker:'diamond'},
    {name:'CogVideoX1.5 5B', color:'#ac7809', marker:'dot',
      ids:{worldphy:'CogVideoX1.5-5B',pai:'CogVideoX1.5-5B-I2V'}}
  ];
  models.forEach(model => {
    model.entries = boards.map(b => b.rows.find(row => row[0] === (model.ids?.[b.id] || model.name)));
  });
  const summary = get('score-comparison');
  const overview = root.querySelector('.benchmark-overview');
  let pinned = null;
  function marker(model, x, y, r) {
    const attrs = {class:'model-point',transform:'translate('+x+' '+y+') scale('+r+')'};
    if (model.marker === 'square') return svg('rect',{...attrs,x:-.92,y:-.92,width:1.84,height:1.84,rx:.16});
    if (model.marker === 'diamond') return svg('path',{...attrs,d:'M 0 -1.26 L 1.26 0 L 0 1.26 L -1.26 0 Z'});
    if (model.marker === 'triangle') return svg('path',{...attrs,d:'M 0 -1.3 L 1.17 .88 L -1.17 .88 Z'});
    return svg('circle',{...attrs,r:1});
  }

  function highlight(index) {
    overview.classList.toggle('comparing', index !== null);
    overview.querySelectorAll('[data-series]').forEach(node => {
      node.classList.toggle('chosen', Number(node.dataset.series) === index);
    });
    summary.querySelectorAll('button').forEach((button,i) => {
      button.setAttribute('aria-pressed', String(i === pinned));
    });
  }

  function interactive(node, index) {
    node.dataset.series = index;
    node.style.setProperty('--series', models[index].color);
    node.addEventListener('pointerenter', e => {
      if (e.pointerType === 'mouse') highlight(index);
    });
    node.addEventListener('pointerleave', e => {
      if (e.pointerType === 'mouse') highlight(pinned);
    });
    node.addEventListener('click', () => {
      pinned = pinned === index ? null : index;
      highlight(pinned);
    });
  }
  document.addEventListener('pointerdown', e => {
    if (pinned !== null && !e.target.closest('#benchmarks [data-series], .scale-options')) {
      pinned = null;
      highlight(null);
    }
  });
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') {
      pinned = null;
      highlight(null);
    }
  });

  function projectLabel() {
    const label = element('span', 'scored-model');
    label.append(element('span', '', project), ' ', element('small', 'score-variant', variant));
    return label;
  }

  function renderSummary() {
    const head = document.createElement('thead');
    const labels = head.insertRow();
    const label = element('th','',t('Model','模型'));
    label.scope = 'col';
    labels.append(label);
    for (const b of boards) {
      const th = element('th');
      th.scope = 'col';
      const a = element('a');
      a.href = '#' + b.id;
      a.dataset.board = b.id;
      a.title = b.name + t(' rankings',' 排名');
      a.setAttribute('aria-label',a.title);
      const short = {ezs:'EZS',pai:'PAI-G'}[b.id];
      a.append(element('span','long-label',b.name),element('span','short-label',short || b.name));
      th.append(a);
      labels.append(th);
    }
    const body = document.createElement('tbody');
    models.forEach((model,i) => {
      const row = body.insertRow();
      if (i === 0) row.className = 'pelican-row';
      interactive(row,i);
      const th = element('th');
      th.scope = 'row';
      const button = element('button');
      button.type = 'button';
      button.addEventListener('focus', () => {
        if (button.matches(':focus-visible')) highlight(i);
      });
      button.addEventListener('blur', () => highlight(pinned));
      const key = svg('svg',{class:'series-key',viewBox:'-15 -15 30 30','aria-hidden':true});
      button.append(key, model.name === project ? projectLabel() : element('span','',model.name));
      th.append(button);
      row.append(th);
      model.entries.forEach((entry, j) => {
        const cell = row.insertCell();
        if (entry) {
          cell.textContent = score(boards[j],entry[1]);
          cell.title = entry[0] + ' · ' + boards[j].name;
        } else {
          cell.className = 'missing';
          cell.textContent = '—';
          cell.setAttribute('aria-label',t('Not reported','暂无成绩'));
        }
      });
    });
    summary.replaceChildren(head,body);
  }

  function renderRankings() {
    const b = selected;
    tabs.forEach(tab => {
      const active = tab.id === b.id;
      tab.setAttribute('aria-selected', active);
      tab.tabIndex = active ? 0 : -1;
    });
    get('ranking-panel').setAttribute('aria-labelledby', b.id);
    get('score-scope').textContent = t(...b.scope) + ' · ' + b.rows.length + t(' models', ' 个模型');
    get('ranking-sources').replaceChildren(...b.sources.map(([name, url, cn = name]) => {
      const link = element('a', '', t(name, cn));
      link.href = url;
      link.target = '_blank';
      link.rel = 'noopener';
      link.append(icon('ArrowUpRight'));
      return link;
    }));
    const note = get('ranking-note');
    note.textContent = b.note ? t(...b.note) : '';
    note.hidden = !b.note;
    const split = Math.ceil(b.rows.length / 2);
    let place = 0;
    const tables = [0, split].map(start => {
      const table = element('table', 'standings-table');
      const end = Math.min(start + split, b.rows.length);
      table.setAttribute('aria-label', b.name + ' · ' + t('Rows ', '第 ') + (start + 1) + '–' + end + t('', ' 行'));
      const head = table.createTHead().insertRow();
      for (const label of [t('Rank','排名'), t('Model','模型'), t('Score','得分')]) {
        const th = element('th', '', label);
        th.scope = 'col';
        head.append(th);
      }
      const body = table.createTBody();
      for (let i = start; i < end; i++) {
        const [model, value] = b.rows[i];
        if (!i || value !== b.rows[i-1][1]) place = i + 1;
        const row = body.insertRow();
        if (model === project) row.className = 'featured';
        row.insertCell().textContent = place;
        const label = model.replace(/-Video2World$/, '');
        const th = element('th');
        th.append(model === project ? projectLabel() : label);
        if (label !== model) {
          th.title = model;
          th.setAttribute('aria-label', model);
        }
        th.scope = 'row';
        if (model === project && b.id !== 'rbench') {
          th.append(' ', element('small', 'local-score', t('Self-eval', '自测')));
        }
        row.append(th);
        const bar = element('i');
        bar.style.setProperty('--score', value * b.scale + '%');
        bar.setAttribute('aria-hidden', true);
        row.insertCell().append(bar, element('span', '', score(b, value)));
      }
      return table;
    });
    get('standings').replaceChildren(...tables);
  }

  function selectBoard(board) {
    selected = board;
    renderRankings();
  }
  // Fragment links from the hero and the overview land on the selected table.
  function showLinkedBoard() {
    const board = boards.find(b => '#' + b.id === location.hash);
    if (board && board !== selected) selectBoard(board);
  }
  addEventListener('hashchange', showLinkedBoard);
  document.addEventListener('click', event => {
    const link = event.target.closest('a[data-board]');
    if (link && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey) {
      const board = boards.find(b => b.id === link.dataset.board);
      if (board && board !== selected) selectBoard(board);
    }
  });
  tabs.forEach((tab, index) => {
    function activate(i) {
      selectBoard(boards[i]);
      const link = new URL(location.href);
      link.hash = selected.id;
      try { history.replaceState(null, '', link); } catch {}
    }
    tab.addEventListener('click', () => activate(index));
    tab.addEventListener('keydown', event => {
      const n = tabs.length;
      const key = {ArrowLeft:(index+n-1)%n, ArrowRight:(index+1)%n, Home:0, End:n-1}[event.key];
      if (key === undefined) return;
      event.preventDefault();
      activate(key);
      tabs[key].focus({preventScroll:true});
    });
  });

  // Each spoke is normalized against the best published or self-evaluated
  // result on that board. Missing observations have no numeric value.
  const scaleButtons = Array.from(root.querySelectorAll('[data-scale]'));
  let zoomed = true;
  for (const button of scaleButtons) {
    button.addEventListener('click', () => {
      zoomed = button.dataset.scale === 'zoom';
      renderRadar();
    });
  }
  function difference(board, value) {
    const gap = value - board.ours[1];
    const unit = board.id === 'worldphy' ? t(' pp',' 个百分点') : '';
    return (gap < 0 ? '−' : '+') + Math.abs(gap).toFixed(board.id === 'rbench' ? 3 : 2) + unit;
  }
  const axes = [[0,-1],[1,0],[0,1],[-1,0]];
  const point = (i,d) => axes[i].map(n => n*d);
  const coordinates = points => points.map(p => p.join(',')).join(' ');

  // A gap only affects geometry. The corresponding table entry and tooltip
  // remain empty, and the return to the origin is dashed.
  function profile(model,ticks) {
    return model.entries.map((entry,j) => {
      if (!entry) return [0,0];
      const ratio = entry[1] / boards[j].rows[0][1];
      const k = ticks.findIndex((v,i) => i > 0 && v >= ratio);
      const within = (ratio-ticks[k-1]) / (ticks[k]-ticks[k-1]);
      return point(j,(k-1 + within) / (ticks.length-1));
    });
  }

  function drawGrid(chart, radius, small, ticks) {
    const defs = svg('defs',{});
    const wash = svg('radialGradient',{id:'pelican-wash',cx:0,cy:0,r:radius,gradientUnits:'userSpaceOnUse'});
    wash.append(svg('stop',{offset:0,'stop-color':'#388cff','stop-opacity':.015}),
      svg('stop',{offset:1,'stop-color':'#307aff','stop-opacity':.16}));
    defs.append(wash);
    chart.append(defs);
    const grid = svg('g',{class:'radar-grid'});
    for (let k=ticks.length-1; k>0; k--) {
      const r = radius * k / (ticks.length-1);
      grid.append(svg('circle',{class:'radar-ring',r}));
    }
    // Small radial ticks trace the outer circle, independent of the data.
    for (let a=0; a<360; a+=5) {
      if (a % 90 === 0) continue;
      grid.append(svg('line',{class:'rim-tick',transform:'rotate('+a+')',
        x1:0, y1:-radius-4, x2:0, y2:-radius-(a%15 === 0 ? 10 : 7)}));
    }
    for (const [i,b] of boards.entries()) {
      const [x,y] = point(i,radius);
      grid.append(svg('line',{x1:0,y1:0,x2:x,y2:y,class:'radar-spoke'}));
      const [lx,ly] = point(i,radius+(x?21:small?46:42));
      const label = svg('text',{
        'text-anchor':x<0?'end':x>0?'start':'middle',
        class:'axis-name',x:lx,y:ly-(small?6:5)
      },b.name);
      label.append(svg('tspan',{class:'axis-value',x:lx,dy:small?31:28},score(b,b.ours[1])));
      grid.append(label);
    }
    chart.append(grid);
  }

  function seriesGroup(css,model,i) {
    const group = svg('g',{class:css, 'data-series':i});
    group.style.setProperty('--series',model.color);
    return group;
  }

  function drawSeries(layers, model, i, vertices, radius, small) {
    const points = vertices.map(([x,y])=>[x*radius,y*radius]);
    const area = seriesGroup('series-fill',model,i);
    area.append(svg('polygon',{class:'model-area',points:coordinates(points)}));
    layers.areas.append(area);

    const line = svg('g',{class:'plot-series'+(!i?' outer-series':'')});
    interactive(line,i);
    const solid = [], returns = [];
    for (const [j,p] of points.entries()) {
      const k = (j+1)%points.length;
      const q = points[k];
      if (model.entries[j] && model.entries[k]) {
        solid.push('M'+p.join(' ')+'L'+q.join(' '));
      } else if (model.entries[j] || model.entries[k]) {
        // Start at the origin so shared spokes have aligned dashes.
        returns.push('M0 0L'+(model.entries[j]?p:q).join(' '));
      }
    }
    if (returns.length) line.append(svg('path',{class:'return-edge',d:returns.join(' ')}));
    const d = solid.join(' ');
    line.append(svg('path',{class:'line-target',d}),svg('path',{class:'series-stroke',d}));
    layers.lines.append(line);

    const dots = svg('g',{class:'series-points'+(!i?' outer-series':'')});
    interactive(dots,i);
    const detail = seriesGroup('model-detail',model,i);
    const displayName = i ? model.name : project + ' · ' + variant;
    detail.append(svg('text',{class:'selected-name',x:-308,y:small?-203:-217},displayName));
    if (i) detail.append(svg('text',{class:'comparison-base',x:-308,y:small?-179:-195},
      t('vs. Pelican','与 Pelican 的分差')));
    points.forEach(([x,y],j) => {
      const entry = model.entries[j];
      if (!entry) return;
      const dist = Math.hypot(x,y);
      const size = !i ? 8.6 : Math.min(5.6, Math.max(2.9,dist-6));
      const dot = marker(model,x,y,size);
      dot.setAttribute('data-board',boards[j].id);
      dots.append(dot);
      if (!i) return;
      const position = dist/radius;
      const horizontal = axes[j][0] !== 0;
      let placement = position < .52 ? .65 : .36;
      if (horizontal) placement = position < .6 ? .70 : .43;
      else if (j === 2 && position < .48) placement = .58;
      // Keep the contours legible when one side of a profile is missing.
      let [tx,ty] = point(j,radius*placement);
      if (horizontal && (!model.entries[0] || !model.entries[2])) {
        ty = model.entries[0] ? 30 : -30;
      } else if (!horizontal && (!model.entries[1] || !model.entries[3])) {
        tx = (model.entries[1] ? -1 : 1) * (j === 2 ? 49 : 40);
      }
      detail.append(svg('text',{class:'selected-score',x:tx,y:ty-3},score(boards[j],entry[1])));
      detail.append(svg('text',{class:j===2?'score-gap world-gap':'score-gap',x:tx,y:ty+(small?20:16)},
        difference(boards[j],entry[1])));
    });
    layers.dots.append(dots);
    layers.labels.append(detail);
  }

  function renderRadar() {
    const small = narrow.matches;
    scaleButtons.forEach(button => {
      button.setAttribute('aria-pressed',String(zoomed === (button.dataset.scale === 'zoom')));
    });
    // Keep small, positive scores apart from the missing-value marker.
    // The focused view expands both ends. Linear uses evenly spaced values.
    const ticks = zoomed ? [0,.1,.5,.8,.95,1] : [0,.2,.4,.6,.8,1];
    const radius = small ? 165 : 192;
    const chart = svg('svg', {
      viewBox:small ? '-320 -245 640 490' : '-320 -258 640 516',
      role:'img', 'aria-describedby':'profile-caption',
      'aria-label':t('Overall scores. Rings as a share of the best score on each benchmark ',
        '各模型总分。各圈占该榜最高分的比例为 ') + ticks.slice(1).map(v=>v*100+'%').join(', ')
    });
    drawGrid(chart,radius,small,ticks);
    const layers = {
      areas:svg('g',{class:'series-areas'}),
      lines:svg('g',{class:'series-lines'}),
      dots:svg('g',{class:'series-dots'}),
      labels:svg('g',{class:'plot-labels'})
    };
    const keys = summary.querySelectorAll('.series-key');
    models.forEach((model,i) => {
      const vertices = profile(model,ticks);
      const mini = vertices.map(([x,y]) => [x*12,y*12]);
      keys[i].replaceChildren(
        svg('polygon',{class:'key-grid',points:coordinates(axes.map((_,j)=>point(j,12)))}),
        svg('polygon',{class:'key-area',points:coordinates(mini)})
      );
      drawSeries(layers,model,i,vertices,radius,small);
    });
    chart.append(layers.areas,layers.lines,layers.dots,
      svg('circle',{class:'score-origin',r:4.8}),layers.labels);
    radar.replaceChildren(chart);
    highlight(pinned);
  }
  narrow.addEventListener('change',renderRadar);
  return () => {
    renderSummary();
    renderRankings();
    renderRadar();
  };
}
