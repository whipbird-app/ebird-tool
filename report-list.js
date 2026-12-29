/* Keep a continuous list while mounting only nearby hotspot reports. */
class HotspotReportList {
  constructor(root, draw, isOpen, restored) {
    this.root=root;
    this.draw=draw;
    this.isOpen=isOpen;
    this.restored=restored;
    this.slots=[];
    this.byId=new Map();
    this.byElement=new Map();
    this.observer=new IntersectionObserver(entries=>{
      for(const {target,isIntersecting} of entries){
        const slot=this.byElement.get(target);
        if(!slot)continue;
        if(isIntersecting)this.mount(slot);
        else if(slot.mounted&&!target.contains(document.activeElement)&&!slot.rows.some(this.isOpen))this.park(slot);
      }
    },{rootMargin:'900px 0px'});
    new ResizeObserver(()=>{
      const width=this.root.clientWidth;
      if(this.width===width)return;
      this.width=width;
      for(const slot of this.slots)if(!slot.mounted){slot.height=0;this.park(slot);}
    }).observe(root);
  }

  reset() {
    this.observer.disconnect();
    this.slots=[];
    this.byId.clear();
    this.byElement.clear();
  }

  park(slot) {
    if(slot.mounted)slot.height=slot.element.offsetHeight;
    slot.mounted=false;
    slot.element.style.minBlockSize=`${slot.height||slot.rows.length*132}px`;
    slot.element.replaceChildren(...['first','last'].map(edge=>{
      const gate=document.createElement('button');
      gate.type='button';
      gate.className='report-list-keyboard-entry';
      gate.textContent=edge==='first'?'Continue to the next hotspots':'Return to the previous hotspots';
      gate.addEventListener('focus',()=>{
        this.mount(slot);
        const controls=[...slot.element.querySelectorAll('button:not([disabled]),a[href],select,summary')]
          .filter(control=>!control.closest('[inert]')&&control.getClientRects().length);
        controls.at(edge==='first'?0:-1)?.focus();
      },{once:true});
      return gate;
    }));
  }

  mount(slot,refresh=false) {
    if(slot.mounted&&!refresh)return;
    slot.mounted=true;
    slot.element.style.minBlockSize='';
    slot.element.innerHTML=slot.rows.map(this.draw).join('');
    this.restored(slot.element);
  }

  render(rows) {
    const sameOrder=rows.length===this.byId.size&&this.slots.every((slot,index)=>
      slot.rows.every((site,offset)=>site.id===rows[index*24+offset].id));
    if(sameOrder){
      for(const slot of this.slots)if(slot.mounted||slot.rows.some(this.isOpen))this.mount(slot,true);
      return;
    }
    this.reset();
    const fragment=document.createDocumentFragment();
    for(let first=0;first<rows.length;first+=24){
      const element=document.createElement('div');
      element.className='report-list-window';
      const slot={element,rows:rows.slice(first,first+24),mounted:false,height:0};
      this.slots.push(slot);
      this.byElement.set(element,slot);
      for(const row of slot.rows)this.byId.set(row.id,slot);
      if(first===0||slot.rows.some(this.isOpen))this.mount(slot);
      else this.park(slot);
      fragment.append(element);
      this.observer.observe(element);
    }
    this.root.replaceChildren(fragment);
  }

  find(id) {
    const slot=this.byId.get(id);
    if(slot)this.mount(slot);
    return this.root.querySelector(`[data-report-id="${CSS.escape(id)}"]`);
  }
}
