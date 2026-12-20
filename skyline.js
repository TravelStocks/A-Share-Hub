// Original panoramic illustration. All geometry is decorative and independent of market data.
(() => {
  const canvas = document.querySelector('#skyline');
  if (!canvas?.getContext) return;
  const g = canvas.getContext('2d');
  const W = 1120, H = 310, shore = 233;
  const ink = '#1a3538', red = '#cc4732', paper = '#faf8f2';
  canvas.width = W * 2; canvas.height = H * 2;
  g.scale(2, 2);
  let seed = 1271;
  function random() {
    seed = (Math.imul(1664525, seed) + 1013904223) >>> 0;
    return seed / 4294967296;
  }
  function fill(color, opacity) { g.globalAlpha = opacity; g.fillStyle = color; }
  function rect(x,y,w,h,alpha=1,color=ink) {
    fill(color,alpha); g.fillRect(x,y,w,h);
  }
  function circle(x,y,r,alpha=1,color=ink) {
    fill(color,alpha); g.beginPath(); g.arc(x,y,r,0,Math.PI*2); g.fill();
  }
  function shape(points,alpha=1,color=ink) {
    fill(color,alpha); g.beginPath();
    for (let i=0;i<points.length;i+=2) g.lineTo(points[i],points[i+1]);
    g.closePath(); g.fill();
  }
  function line(points,alpha=.6,w=1,color=ink) {
    g.beginPath(); g.globalAlpha=alpha; g.lineWidth=w; g.strokeStyle=color;
    for(let i=0;i<points.length;i+=2) g.lineTo(points[i],points[i+1]);
    g.stroke();
  }
  function ridge(heights,opacity,freq) {
    let drift = 0;
    const grad=g.createLinearGradient(0,80,0,shore);
    grad.addColorStop(0,ink);grad.addColorStop(.7,'#567375');grad.addColorStop(1,'#95a6a0');
    const pts=[0,shore];
    for(let x=0;x<=W;x++) {
      const p=x/W*(heights.length-1), k=Math.floor(p), a=heights[k];
      drift=drift*.89+(random()-.5)*3;
      const y=a+((heights[k+1]??a)-a)*(p-k)+drift+3*Math.sin(x/10+freq)+2*Math.cos(x/6);
      pts.push(x,y);
    }
    shape([...pts,W,shore],opacity,grad);
  }
  // River fog, the sun and a chain of distant hills
  circle(568,115,42,.91,red);
  for(let i=0;i<180;i++) rect(510+random()*92,135+random()*21,4+random()*48,.5,random()*.32,paper);
  ridge([196,175,174,135,147,118,141,127,156,169,155,129,122,144,100,116,79,101,72],.12,0);
  ridge([202,176,202,170,177,163,137,166,176,162,183,130,160,180,149,136,121,112],.18,1);
  ridge([228,204,218,196,172,198,190,166,181,195,179,167,187,165,188,149,128],.22,4);
  for(let i=0;i<180;i++) rect(random()*W,164+random()*62,random()*165,.75,random()*.44,paper);
  function skyline(from,to,min,max,base,width,alpha) {
    for (let x=from;x<to;) {
      const w=(.46+random())*width, h=min+(max-min)*random(), y=base-h;
      const opacity=alpha*(.55+random()*.45);
      rect(x,y,w,h,opacity);
      if(random()<.6) rect(x+w*.28,y-3,w*.53,3,opacity);
      if(random()<.15) rect(x+w*.5,y-10,.85,10,opacity);
      if (w>12) {
        rect(x+w*.7,y,w*.25,h,.17,paper);
        const n=random()>.5;
        if(n) for(let a=y+2;a<base;a+=3)rect(x+1,a,w*.58,.7,.34,paper);
        else for(let a=x+2;a<x+w;a+=3)rect(a,y+1,.65,h-1,.35,paper);
      }
      x+=w+1+random()*4;
    }
  }
  skyline(255,1120,12,54,226,10,.21);
  skyline(383,1105,12,68,228,15,.29);
  skyline(639,1059,30,91,227,20,.35);
  // Oriental Pearl
  const x=687;
  rect(x-.78,27,1.56,45,.91);
  rect(x-1.8,51,3.6,35,.92);
  for(let a=55;a<73;a+=5) rect(x-2.8,a,5.6,1,.75);
  rect(x-3.2,71,6.4,54,.95);
  [0,-5.5,5.5].forEach(dx=>rect(x+dx-1.9,110,3.8,98,.94));
  for(let a=132;a<=172;a+=11)circle(x,a,5.5);
  line([x,167,x-25,228],.85,4);line([x,167,x+25,228],.85,4);
  for(const [y,r] of [[85,5.6],[112,13.6],[184,18.8]]) {
    circle(x,y,r,.96);rect(x-r*1.11,y-1,r*2.22,2,.94);
    for(let j=-r*.7;j<r*.8;j+=2.5)rect(x-r*.78,y+j,r*1.55,.5,.46,paper);
    circle(x-r*.34,y-r*.35,r*.26,.24,paper);
  }
  // The three towers of Lujiazui
  const j=803;
  rect(j-.8,70,1.6,31);rect(j-2,88,4,10);
  for(let k=0;k<13;k++) {
    const y=96+k*7.9, w=4+Math.pow(k,.79)*2.05;
    rect(j-w,y,w*2,224-y,.94);
    for(let t=0;t<3;t++) rect(j-w+1,y+t*2.5,w*2-2,.75,.44,paper);
    rect(j-w-1,y,2*w+2,1);
  }
  rect(j-5,101,3,100,.45,paper);
  shape([830,224,835,64,864,57,868,224],.9);
  shape([838,69,860,64,856,87,843,89],.99,paper);
  shape([835,64,844,223,829,223],.27,paper);
  for(let y=93;y<194;y+=2.6)rect(836,y,28,.6,.38,paper);
  line([862,61,846,220],.45,1.3,paper);
  g.beginPath();g.moveTo(875,222);g.bezierCurveTo(879,144,904,91,890,37);g.quadraticCurveTo(909,32,920,24);
  g.bezierCurveTo(941,85,922,178,926,222);g.closePath();fill(ink,.91);g.fill();
  for(let i=0;i<19;i++) {
    g.beginPath();g.moveTo(890+1.6*i,38-.6*i);
    g.bezierCurveTo(899+i*2,96-i,880+i*2.1,138+i,877+2.6*i,220);
    g.strokeStyle=paper;g.lineWidth=i===10?1.7:.64;g.globalAlpha=i<10?.49:.24;g.stroke();
  }
  for(let a=0;a<8;a++) line([891+a*.6,38+a*2.1,920+a*.6,26+a*2.3],.34,.7,paper);
  skyline(485,638,11,48,228,17,.43);
  skyline(730,791,53,91,227,23,.77);
  skyline(953,1094,46,117,228,25,.66);
  skyline(574,1120,14,43,230,18,.84);
  skyline(332,1120,3,26,231,14,.69);
  for(let i=0;i<400;i++) circle(345+random()*775,228-random()*4,random()*5,.22);
  for(let i=0;i<250;i++)rect(190+random()*930,220+random()*12,6+random()*80,random()*1.2,.29,paper);
  rect(290,231,830,2,.66);
  // Wind on water; retain broken horizontal strokes in the reflections.
  for(let i=0;i<1950;i++) {
    const y=random()**2*76, u=random()*W;
    const alpha=(1-y/76)*random()*(u>600?.35:.18);
    rect(u,shore+y,random()*27+.5,.45+random()*.85,alpha);
  }
  for(const [x0,w] of [[687,19],[801,16],[851,18],[902,32],[568,27],[1001,24]]) {
    for(let i=0;i<215;i++) {
      const y=75*random(), u=x0+(random()-.5)*(w+y*.48);
      rect(u-6,shore+y,random()*17,.3+random()*1.3,(1-y/75)*random()*.58,x0===568?red:ink);
    }
  }
  // A small sailing junk on the Huangpu
  const s=465, b=257;
  shape([s-31,b-6,s-5,b-2,s+27,b-6,s+21,b,s-20,b+1],.98);
  line([s,b-2,s-2,b-58],1,1.2);
  shape([s-3,b-54,s-16,b-43,s-21,b-12,s-2,b-9],.98,red);
  shape([s+1,b-42,s+11,b-36,s+17,b-12,s+2,b-10],.92,red);
  for(let n=0;n<6;n++) line([s-15-n,b-41+5.6*n,s-3,b-45+6*n],.55,.65);
  line([s-2,b-56,s+24,b-6],.7,.65);
  for(let i=0;i<80;i++)rect(s-25+44*random(),b+2+random()*13,14*random(),.75,.28);
  for(const [u,v,k] of [[376,97,1.1],[405,110,.84],[440,94,.68],[427,102,.45],[325,118,.55],[468,111,.4],[357,111,.5]]) {
    g.save();g.translate(u,v);g.scale(k,k);g.rotate((random()-.5)*.55);
    g.beginPath();g.moveTo(-11,-5);g.quadraticCurveTo(-4,-6,0,0);g.quadraticCurveTo(4,-5,11,-4);
    g.quadraticCurveTo(4,-3,0,2);g.quadraticCurveTo(-3,-3,-11,-5);fill(ink,.86);g.fill();g.restore();
  }
  // Fine print texture
  for(let i=0;i<36000;i++) rect(210+random()*910,24+random()*224,random()*1.7,.8,random()*.42,paper);
})();
