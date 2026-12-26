// Explicit, one-way import from daily-trading-workbench's public v1 schema.
// Never run on page load, write back, or inspect free-form reviews and trades.
(() => {
  'use strict';
  const paperKey='daily-trading-workbench-v1';
  const waveKey='second-wave-watchlist-v1';
  const dayOK=d=>typeof d==='string'&&/^\d{4}-\d\d-\d\d$/.test(d)&&
    Number.isFinite(Date.parse(d))&&new Date(d).toISOString().slice(0,10)===d;
  const today=()=>new Date(Date.now()+28800000).toISOString().slice(0,10);
  const field=x=>typeof x==='string'?x.normalize('NFKC').trim():'';
  const theme=x=>{
    const s=field(x);
    return /^[\p{L}\d +·&/()_-]{1,35}$/u.test(s)&&!['原文未明确','待核','未填写','无'].includes(s)?s:'';
  };
  const venueOf=code=>!/^\d{6}$/.test(code)||code==='000000'?'':/^(600|601|603|605|688|689)/.test(code)?'SH':
    /^(000|001|002|003|300|301)/.test(code)?'SZ':/^(4|8|92)/.test(code)?'BJ':'';
  function security(value,byName){
    // Only accept a security identifier from a declared stock-name field.
    // Reject ambiguous prose rather than guessing from names or other numbers.
    const s=field(value);
    if(!s||s.length>48||/[0-9]+(?:元|万元|亿元|股|%)|金额|持仓|买入|卖出|余额|账户|成本/.test(s))return null;
    const match=s.match(/^(.*?)\s*[\[(]?\s*(?:(SH|SZ|BJ)[. ]?)?(\d{6})(?:\.(SH|SZ|BJ))?\s*[\])]?\s*(.*)$/iu);
    if(!match){
      const code=byName.get(s);
      return code?{code,name:s}:null;
    }
    const [,left,prefix,code,suffix,right]=match;
    if(left&&right||/\d{6}/.test(left+right)||/^\d/.test(right)||/\d$/.test(left))return null;
    const venue=venueOf(code);
    if(!venue||[prefix,suffix].some(v=>v&&v.toUpperCase()!==venue))return null;
    const name=(left||right).trim();
    if(name&&(!/^[\p{L}\d* ·-]{1,16}$/u.test(name)||!/[\p{L}]/u.test(name)||/^(股|元|万元|亿元)$/.test(name)))return null;
    return {code,name};
  }
  function parse(day,prevDay,visible,papers,waves,current){
    if(!dayOK(day)||!dayOK(prevDay)||prevDay>=day)return [];
    const latest=Array.isArray(papers)?papers.filter(p=>p?.date===prevDay):[];
    const out=new Map(),byName=new Map();
    for(const s of Array.isArray(visible)?visible:[]){
      const name=field(s?.name),code=s?.code;
      if(!name||typeof code!=='string'||!venueOf(code))continue;
      byName.set(name,byName.has(name)&&byName.get(name)!==code?null:code);
    }
    function add(fieldValue,group,sourceDate){
      for(const token of field(fieldValue).split(/[、,;\n|/]+/)){
        const s=security(token,byName);
        if(!s)continue;
        const old=out.get(s.code);
        if(!old)out.set(s.code,{...s,group:theme(group),kind:'watch',date:sourceDate});
        else if(old.date===sourceDate){old.name||=s.name;old.group||=theme(group)}
      }
    }
    // lpStock and f66 are candidates, never evidence of a position.
    const answers=latest.length===1?latest[0].paper?.answers:null;
    if(answers&&typeof answers==='object'&&!Array.isArray(answers)){
      add(answers.lpStock,answers.lpTheme,prevDay);
      for(let i=0;i<4;i++)add(answers['f66_'+i+'_1'],answers['f66_'+i+'_2'],prevDay);
    }
    // The second-wave pool is undated. Never include it in historical imports.
    if(day===current&&Array.isArray(waves))for(const row of waves)add(row?.name,'','');
    return [...out.values()];
  }
  function read(day,prevDay,visible=[]){
    if(!dayOK(day)||!dayOK(prevDay)||prevDay>=day)return [];
    const current=today();
    function get(key){
      try{
        const raw=window.localStorage.getItem(key);
        return raw?JSON.parse(raw):[];
      }catch{return []}
    }
    return parse(day,prevDay,visible,get(paperKey),day===current?get(waveKey):[],current);
  }
  if(typeof module==='object'&&module.exports)module.exports={read,parse};
  else window.PlanImport={read};
})();
