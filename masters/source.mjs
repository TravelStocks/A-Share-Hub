import {desc,isDay,moonDay} from './model.mjs';

const base=new URL('../../Wujiang-Moon/',import.meta.url);
export const cn=(ms=Date.now())=>{
  const t=new Date(ms+8*3600000),iso=t.toISOString();
  const day=iso.slice(0,10),hm=iso.slice(11,16).replace(':','');
  const weekday=t.getUTCDay()%6!==0;
  return {day,hm,weekday,poll:weekday&&((hm>='0925'&&hm<='1131')||(hm>='1259'&&hm<='1505'))};
};
async function json(path){
  const res=await fetch(new URL('data/'+path,base),{credentials:'omit',cache:'no-cache',signal:AbortSignal.timeout(9500)});
  if(!res.ok)throw Error('归档暂不可用');
  return res.json();
}
async function engine(){
  return import(new URL('engine.mjs',base).href);
}
export class MoonStore {
  constructor(){
    this.days=[];this.archive=new Map();this.missing=new Set();this.raw=null;this.error='';this.current=null;
    this.provisional=null;this.jobs=new Map();this.readIndexAt=0;
  }
  async index(){
    const [mod,index,latest]=await Promise.allSettled([engine(),json('days.json'),json('latest.json')]);
    if(mod.status!=='fulfilled')throw Error('策略计算模块暂不可用');
    this.engine=mod.value;
    const now=this.engine.clock();
    const snap=latest.value;
    const indexDays=Array.isArray(index.value)?desc(index.value).filter(d=>d<=now.day):[];
    if(snap&&isDay(snap.day)&&snap.day<=now.day&&snap.stamp==='1500'&&snap.marketTime==='1500'){
      this.accept(snap);
    }
    this.days=desc([...indexDays,...this.archive.keys(),...this.days]);
    if(!this.days.length)throw Error('暂未取得有效交易日');
    if(index.status==='rejected'||latest.status==='rejected')this.error='部分归档暂不可用，显示已取得的记录';
    this.readIndexAt=Date.now();
  }
  accept(raw){
    const record=moonDay(raw,this.engine,this.engine.clock(),true);
    this.archive.set(raw.day,record);this.missing.delete(raw.day);
    if(!this.raw||this.raw.day<=raw.day)this.raw=raw;
    if(this.current?.day<=raw.day)this.current=null;
    if(this.provisional?.day<=raw.day)this.provisional=null;
    // Keep only the normalized values needed for historical screens.
    const {up,down,zt,dt,broken,index}=raw;
    record.market={up,down,zt,dt,broken,index};
  }
  async load(day){
    if(!day||!this.days.includes(day)||this.archive.has(day))return;
    if(this.jobs.has(day))return this.jobs.get(day);
    const task=json('daily/'+day+'.json').then(s=>{
      if(day!==s.day||s.stamp!=='1500'||s.marketTime!=='1500')throw Error('归档日期不符');
      this.accept(s);
    }).catch(()=>{this.missing.add(day)}).finally(()=>this.jobs.delete(day));
    this.jobs.set(day,task);
    return task;
  }
  get live(){
    if(!this.current||!this.engine)return null;
    const now=this.engine.clock();
    if(this.current.day!==now.day)return null;
    const d=moonDay(this.current,this.engine,now,false);
    if(!d.live&&d.phase!=='午间休市'&&d.phase!=='收盘竞价'&&d.phase!=='行情延迟')return null;
    return d;
  }
  get dates(){return desc([this.live?.day,this.provisional?.day,...this.days])}
  read(day){return this.archive.get(day)||(this.live?.day===day?this.live:this.provisional?.day===day?this.provisional:null)}
  async refresh(force=false){
    this.error='';
    if(force||!this.engine||Date.now()-this.readIndexAt>240000)await this.index();
    const now=this.engine.clock();
    if(this.days[0])await this.load(this.days[0]);
    if(!now.weekday||now.hm<'0930'||this.archive.has(now.day))return;
    if(this.current?.day!==now.day)this.current=null;
    if((now.hm>='1132'&&now.hm<'1300'&&this.current)||this.provisional?.day===now.day)return;
    try{
      const api=await import(new URL('feeds.mjs',base).href);
      const raw=await api.collect(this.current||this.raw,now);
      if(raw.day!==now.day)throw Error('等待当日行情');
      if(this.current?.day===raw.day&&raw.stamp<this.current.stamp)throw Error('行情时标回退');
      if(now.hm>='1500'){
        api.validateClose(raw);
        this.provisional={...moonDay(raw,this.engine,now,true),temporary:true};
        this.current=null;
      }else{
        moonDay(raw,this.engine,now,false);
        this.current=raw;
      }
    }catch(e){
      this.current=null;
      this.error='未获取完整的同日行情，暂停触发，保留最近归档';
    }
  }
}
