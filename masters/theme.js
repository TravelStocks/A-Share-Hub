(()=>{
 const html=document.documentElement,key='ashare-hub:theme';
 function set(theme){html.dataset.theme=theme==='dark'?'dark':'light'}
 try{set(localStorage.getItem(key))}catch{}
 if(self!==top){
   html.classList.add('embedded');
   try {
     const parentRoot=parent.document.documentElement;
     const mirror=()=>set(parentRoot.dataset.theme);
     mirror();
     new MutationObserver(mirror).observe(parentRoot,{attributes:true,attributeFilter:['data-theme']});
   }catch{}
 }
 addEventListener('storage',e=>{if(e.key===key)set(e.newValue)});
 addEventListener('DOMContentLoaded',()=>{
   document.getElementById('theme').onclick=()=>{
     set(html.dataset.theme==='dark'?'light':'dark');
     try{localStorage.setItem(key,html.dataset.theme)}catch{}
   };
 });
})();
