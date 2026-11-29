'use strict';

const inks = ['#347fa1','#3a9087','#6879a6','#628b6b','#8473a5','#508caa','#9a795e','#657c82'];
const turn = 2 * Math.PI;
const limit = (number, min, max) => Math.max(min, Math.min(number, max));

function researchGraph(fields, selected) {
  const nodes = [{key:'notebook', type:'core', label:'Research', tint:'#4f7387'}];
  fields.forEach((field, index) => {
    const id = field.dataset.field, tint = inks[index % inks.length];
    const parent = 'q-' + id;
    const title = field.querySelector('h2').textContent;
    nodes.push({key:parent,type:'topic',parent:'notebook',tint,label:title,title,group:'field',id,branch:selected===id});
    for (const paper of field.querySelectorAll('.paper')) {
      nodes.push({key:'p-'+paper.id,type:'record',parent,tint,title:paper.querySelector('.read').textContent,group:'paper',id:paper.id,
        active:location.hash==='#note/'+paper.id || location.hash==='#'+paper.id});
    }
    for (const note of field.querySelectorAll('.research-note')) {
      nodes.push({key:'n-'+note.id,type:'record',parent,tint,title:note.querySelector('.note-source').textContent,
        group:'research-note',id:note.id,active:location.hash==='#research-note/'+note.id});
    }
    const work = fieldRecords(id,'records');
    if (work.length) {
      nodes.push({key:'live-'+id,type:'record',parent,tint,title:work.length+' published notebook records',group:'records',id,
        active:selected===id && (location.hash.startsWith('#field/') || location.hash==='#records' || location.hash==='#rounds')});
    }
  });
  return nodes;
}

class ResearchMap {
  constructor(section, choose) {
    this.section = section;
    this.canvas = section.querySelector('canvas');
    this.ctx = this.canvas.getContext('2d');
    this.layer = section.querySelector('#nodes');
    this.choose = choose;
    this.nodes = [];
    this.time = 0;
    this.home = {yaw:-.13,pitch:.14};
    this.view = {...this.home};
    this.target = {...this.home};
    const motion = document.getElementById('motion');
    const reduced = matchMedia('(prefers-reduced-motion: reduce)');
    this.setMotion = paused => {
      this.paused = paused;
      motion.setAttribute('aria-pressed',String(paused));
      motion.textContent = paused ? 'Resume flow' : 'Pause flow';
      document.body.classList.toggle('paused',paused);
      this.restart();
    };
    motion.addEventListener('click',() => this.setMotion(!this.paused));
    reduced.addEventListener('change',event => this.setMotion(event.matches));
    document.addEventListener('visibilitychange',() => this.restart());
    this.resize = new ResizeObserver(() => {
      this.width = section.clientWidth;
      this.height = section.clientHeight;
      this.compact = this.width < 660 || this.height < 305;
      this.canOrbit = this.width >= 278 && this.height >= 350;
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      this.canvas.width = Math.round(this.width * dpr);
      this.canvas.height = Math.round(this.height * dpr);
      this.ctx?.setTransform(dpr,0,0,dpr,0,0);
      this.setViewMode();
    });
    this.motionControls = document.getElementById('map-camera');
    this.viewMode = document.getElementById('map-mode');
    this.viewMode.onclick = () => {
      this.preferList = !this.isList;
      this.setViewMode();
    };
    this.bindCamera();
    this.resize.observe(section);
    this.setMotion(reduced.matches);
  }

  setViewMode() {
    this.isList = this.compact && (!this.canOrbit || this.preferList);
    this.isOverview = this.compact && !this.isList;
    this.section.classList.toggle('compact-map',!!this.isList);
    this.section.classList.toggle('overview-map',!!this.isOverview);
    this.section.tabIndex = this.isList ? -1 : 0;
    if (this.isList) this.section.removeAttribute('aria-describedby');
    else this.section.setAttribute('aria-describedby','map-instructions');
    this.motionControls.hidden = this.compact;
    document.getElementById('motion').hidden = this.compact;
    this.viewMode.hidden = !this.compact || !this.canOrbit;
    this.viewMode.textContent = this.isList ? 'Orbit view' : 'List view';
    this.layout();
    this.restart();
  }

  bindCamera() {
    const controls = {ArrowLeft:[-.17,0],ArrowRight:[.17,0],ArrowUp:[0,-.12],ArrowDown:[0,.12]};
    const rotate = direction => {
      const [yaw,pitch] = controls[direction];
      this.orbit(this.target.yaw+yaw,this.target.pitch+pitch);
    };
    const reset = () => this.orbit(this.home.yaw,this.home.pitch);
    this.motionControls.querySelector('[data-camera=left]').onclick = () => rotate('ArrowLeft');
    this.motionControls.querySelector('[data-camera=right]').onclick = () => rotate('ArrowRight');
    this.motionControls.querySelector('[data-camera=reset]').onclick = reset;
    this.section.addEventListener('keydown', event => {
      if (this.isList || event.target !== this.section || event.altKey || event.ctrlKey || event.metaKey) return;
      if (Object.hasOwn(controls,event.key)) rotate(event.key);
      else if (event.key === 'Home') reset();
      else return;
      event.preventDefault();
    });
    this.section.addEventListener('pointerdown', event => {
      if (this.isList || event.button !== 0 || event.target.closest('.vertex')) return;
      this.drag = {id:event.pointerId,x:event.clientX,y:event.clientY,...this.target};
      this.section.setPointerCapture(event.pointerId);
      this.section.classList.add('orbiting');
    });
    this.section.addEventListener('pointermove', event => {
      if (this.drag?.id !== event.pointerId) return;
      this.orbit(this.drag.yaw+(event.clientX-this.drag.x)*.0045, this.drag.pitch+(event.clientY-this.drag.y)*.0045);
    });
    const end = () => {
      this.drag = null;
      this.section.classList.remove('orbiting');
    };
    this.section.addEventListener('lostpointercapture',end);
  }

  orbit(yaw,pitch) {
    this.target.yaw = limit(yaw, -.41, .41);
    this.target.pitch = limit(pitch, -.36, .36);
    this.restart();
  }

  makeControl(node) {
    const core = node.type === 'core';
    const element = document.createElement(core ? 'a' : 'button');
    element.dataset.key = node.key;
    element.setAttribute('aria-haspopup','dialog');
    element.style.setProperty('--tint',node.tint);
    if (core) {
      element.href = '#rounds';
      const img = document.createElement('img');
      img.src = 'site/assets/torus.png';
      img.alt = '';
      element.append(img);
    } else {
      element.type = 'button';
      const dot = document.createElement('span');
      dot.className = 'dot';
      element.append(dot);
      element.addEventListener('click',() => this.choose(node.group,node.id,element));
    }
    const label = document.createElement('span');
    label.className = 'label';
    element.append(label);
    return element;
  }

  update(fields,selected) {
    const nodes = researchGraph(fields,selected);
    const signature = JSON.stringify(nodes);
    if (signature === this.signature) return;
    this.signature = signature;
    const existing = new Map(this.nodes.map(node => [node.key,node.el]));
    const parents = new Map();
    for (const node of nodes) {
      const element = existing.get(node.key) || this.makeControl(node);
      existing.delete(node.key);
      node.el = element;
      element.className = ['vertex',node.type,node.group === 'paper' ? 'paper-node' : '',node.group === 'research-note' ? 'note-node' : '',node.branch ? 'branch' : '',node.active ? 'active' : ''].filter(Boolean).join(' ');
      element.title = node.type === 'core' ? 'Open research notebook' : node.title;
      element.setAttribute('aria-label',element.title);
      element.lastElementChild.textContent = node.label || node.title;
      if (node.type === 'topic') {
        const group = element.parentElement || document.createElement('div');
        group.className = 'map-cluster';
        group.style.setProperty('--cluster',node.tint);
        if (!element.isConnected) {
          group.append(element);
          this.layer.append(group);
        }
        parents.set(node.key,group);
      } else if (!element.isConnected) {
        (parents.get(node.parent) || this.layer).append(element);
      }
    }
    for (const element of existing.values()) element.remove();
    this.nodes = nodes;
    this.layout();
    this.restart();
  }

  layout() {
    if (!this.width || !this.height || !this.nodes.length) return;
    const [root] = this.nodes;
    const topics = this.nodes.filter(node => node.type === 'topic');
    const sector = turn / topics.length;
    this.rx = Math.max(140, (this.width-115)*.48);
    this.ry = Math.max(82, (this.height-87)*.48);
    this.distance = Math.max(610, this.rx*2.6);
    const depth = this.isOverview ? 58 : Math.min(150, this.ry*.94);
    const place = (node, angle, radius, z) => {
      node.x = this.rx * radius * Math.cos(angle);
      node.y = this.ry * radius * Math.sin(angle);
      node.z = z;
    };
    Object.assign(root,{x:0,y:0,z:depth*.4,phase:0});
    topics.forEach((topic,index) => {
      const angle = -Math.PI / 2 + .19 + index * sector;
      const phase = index + 1;
      place(topic,angle,.72+(.045*Math.cos(phase*2.4)),depth*Math.cos(phase*2.15)*.67);
      topic.phase = phase;
      if (this.isOverview) {
        const rows = Math.ceil(topics.length / 2);
        const lane = index < rows ? -1 : 1;
        const row = index % rows;
        topic.x = this.width * lane * (.29 + .019*Math.sin(phase*2.2));
        topic.y = this.ry * (2 * (row+.5)/rows - 1);
        if (lane === 1) topic.y += 12;
        return;
      }
      const children = this.nodes.filter(node => node.parent === topic.key);
      const outside = Math.ceil(children.length / 2);
      children.forEach((node,i) => {
        const inner = i >= outside;
        const count = inner ? children.length - outside : outside;
        const lane = inner ? i - outside : i;
        const offset = ((lane+.5) / count - .5) * sector * .88;
        place(node,angle+offset,inner ? .45 : .98,
          topic.z+depth*(inner ? -.6 : .6)*Math.sin((i+1)*2.4));
        node.phase = phase*4+i+1;
      });
    });
    this.visibleNodes = this.isOverview ? [root,...topics] : this.nodes;
    const byKey = new Map(this.visibleNodes.map(node => [node.key,node]));
    this.edges = this.visibleNodes.slice(1).map(node => [byKey.get(node.parent),node]);
  }

  restart() {
    cancelAnimationFrame(this.frame);
    this.last = 0;
    if (this.isList || !this.edges) return;
    if (this.paused || document.hidden) Object.assign(this.view,this.target);
    this.paint();
    if (!this.paused && !document.hidden && !document.getElementById('drawer').open && this.needsFrame()) {
      this.frame = requestAnimationFrame(time => this.tick(time));
    }
  }

  needsFrame() {
    return !this.isOverview || Math.abs(this.view.yaw-this.target.yaw) + Math.abs(this.view.pitch-this.target.pitch) > .001;
  }

  tick(now) {
    const delta = this.last ? Math.min(now-this.last,50) : 16;
    this.last = now;
    const ease = 1 - Math.exp(-delta/120);
    this.view.yaw += (this.target.yaw-this.view.yaw)*ease;
    this.view.pitch += (this.target.pitch-this.view.pitch)*ease;
    if (!this.isOverview) this.time += delta/1000;
    this.paint();
    if (this.needsFrame()) this.frame = requestAnimationFrame(time => this.tick(time));
  }

  separateRecords() {
    const nodes = this.visibleNodes;
    for (let pass=0;pass<5;pass++) {
      for (let i=0;i<nodes.length;i++) {
        const node = nodes[i];
        if (node.type !== 'record') continue;
        const a = node.position;
        for (let j=0;j<nodes.length;j++) {
          const other = nodes[j];
          if (i === j || (j > i && other.type === 'record')) continue;
          const b = other.position;
          const dx = a.x - b.x, dy = a.y - b.y;
          const gap = Math.hypot(dx,dy);
          const minimum = other.type === 'core' ? 49 : 24;
          if (gap >= minimum) continue;
          const adjustment = (minimum-gap) * (other.type === 'record' ? .5 : 1);
          const sx = gap < .01 ? adjustment : adjustment*dx/gap;
          const sy = gap < .01 ? 0 : adjustment*dy/gap;
          a.x += sx;
          a.y += sy;
          if (other.type === 'record') {
            b.x -= sx;
            b.y -= sy;
          }
        }
      }
    }
  }

  paint() {
    const ctx = this.ctx, t = this.time;
    const yaw = this.view.yaw, pitch = this.view.pitch;
    const sx = Math.sin(pitch), cx = Math.cos(pitch), sy = Math.sin(yaw), cy = Math.cos(yaw);
    const project = (x,y,z) => {
      const horizontal = x*cy + z*sy;
      const depth = z*cy - x*sy;
      const vertical = y*cx - depth*sx;
      const zCamera = y*sx + depth*cx;
      const scale = this.distance/(this.distance-zCamera);
      return {x:this.width*.5+horizontal*scale,y:this.height*.49+vertical*scale,scale};
    };
    for (const node of this.visibleNodes) {
      const drift = this.paused || this.isOverview || node.type === 'core' ? 0 : node.type === 'topic' ? 3 : 5;
      node.position = project(node.x,node.y,node.z + drift*Math.sin(t*.8+node.phase));
    }
    if (!this.isOverview) this.separateRecords();
    for (const node of this.visibleNodes) {
      const position = node.position;
      const x = limit(position.x,20,this.width-20), y = limit(position.y,22,this.height-40);
      position.x = x;
      position.y = y;
      node.el.style.setProperty('--x',x+'px');
      node.el.style.setProperty('--y',y+'px');
      node.el.style.setProperty('--scale',position.scale);
      node.el.style.zIndex = Math.round(position.scale*100);
      node.el.dataset.tooltipX = x < 105 ? 'left' : x > this.width-105 ? 'right' : 'center';
      node.el.dataset.tooltipY = y < 90 ? 'below' : 'above';
    }
    if (!ctx) return;
    ctx.clearRect(0,0,this.width,this.height);
    for (const radius of [.44,.72,.99]) {
      ctx.beginPath();
      for (let i=0;i<=72;i++) {
        const angle = i*turn/72;
        const {x,y} = project(this.rx*radius*Math.cos(angle),this.ry*radius*Math.sin(angle),-68);
        if (i===0) ctx.moveTo(x,y); else ctx.lineTo(x,y);
      }
      ctx.lineWidth = 1;
      ctx.globalAlpha = .53;
      ctx.strokeStyle = '#cad8e1';
      ctx.stroke();
    }
    for (const [parent,node] of this.edges) {
      const a = parent.position, b = node.position;
      const bend = node.type === 'topic' ? .16 : -.09;
      const control = project((parent.x+node.x)/2-(node.y-parent.y)*bend,
        (parent.y+node.y)/2+(node.x-parent.x)*bend,(parent.z+node.z)/2+20);
      const lit = node.branch || node.active;
      ctx.beginPath();
      ctx.moveTo(a.x,a.y);
      ctx.quadraticCurveTo(control.x,control.y,b.x,b.y);
      ctx.strokeStyle = node.tint;
      ctx.lineWidth = b.scale*(lit ? 1.75 : node.type === 'topic' ? 1.25 : 1);
      ctx.globalAlpha = lit ? .9 : .48;
      ctx.stroke();
      if (this.paused || this.isOverview) continue;
      const progress = (t*(lit ? .15 : .095) + node.phase*.287)%1;
      const point = p => [(1-p)**2*a.x+2*(1-p)*p*control.x+p*p*b.x,(1-p)**2*a.y+2*(1-p)*p*control.y+p*p*b.y];
      for (let i=3;i>=0;i--) {
        const p = progress-i*.015;
        if (p < 0) continue;
        const [x,y] = point(p);
        ctx.beginPath();
        ctx.arc(x,y,b.scale*(2.2-i*.32),0,turn);
        ctx.fillStyle = node.tint;
        ctx.globalAlpha = (lit ? .95 : .68)*(1-i/4);
        ctx.fill();
      }
    }
    ctx.globalAlpha = 1;
  }
}
