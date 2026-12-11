// ---------- SCENE 1: "You relax, we clean" (robe, stool, vodka glass, newspaper over the face)
SC.relax=(function(){
  const T={knock:1.4,door:2.0,enterEnd:3.2,workEnd:8.4,waveEnd:9.2,exitEnd:10.2,reveal:9.6,cap1:10.7,cap2:11.4,end:12.8};
  const junk=[['shirt',170,1300,C.blue,.9,5.0],['sock',900,1290,0,1,5.4],['crumple',700,1270,0,1,5.8],['crumple',250,1430,0,1,6.2],['cup',830,1440,0,1,6.6],['shirt',600,1490,C.pink,.9,7.0],['sock',420,1255,0,1,7.4],['crumple',980,1400,0,1,7.8]];
  const hits=[];
  [T.knock,T.knock+.28,T.knock+.56].forEach(x=>hits.push({t:x,type:'knock'}));
  hits.push({t:T.door,type:'whoosh'},{t:T.door+.9,type:'pop'});
  for(let x=3.4;x<T.workEnd;x+=.98)hits.push({t:x,type:'swish'});
  [4.2,5.7,7.2].forEach(x=>hits.push({t:x,type:'spray'}));
  junk.forEach(j=>hits.push({t:j[5],type:'poof'}));
  [7.6,7.8,8.0,8.2,8.4,8.6].forEach((x,i)=>hits.push({t:x,type:'ding',n:i}));
  hits.push({t:T.reveal,type:'tada'},{t:T.cap1,type:'pop'},{t:T.cap2,type:'pop2'},{t:T.end,type:'whoosh'},{t:T.end+.35,type:'pop'},{t:T.end+.75,type:'pop'},{t:T.end+1.15,type:'pop'},{t:T.end+1.6,type:'ding',n:5});
  function cleaner(x,fy,s,t,work){ // returns pose+extra for a cleaner at time t; work(t,x,fy,s) -> {pose,extra}
    return work(t,x,fy,s)}
  const OUT={shoe:C.ink,torso:C.green,torsoW:52*0.72,sleeves:C.green,sleeveW:24,hair:'cap',cap:C.dgreen,face:1,nn:true};
  function walkPath(t,t0,t1,from,to){const u=clamp((t-t0)/(t1-t0));return[lerp(from[0],to[0],u),lerp(from[1],to[1],u),u]}
  function drawCleaner(t,id){ // 'A' mop, 'B' broom, 'C' window
    const cfg={A:{tx:360,fy:1400,s:.74,d:0},B:{tx:800,fy:1380,s:.72,d:.15},C:{tx:215,fy:1195,s:.62,d:.3}}[id];
    const door=[1000,1170];let x,fy,ph=0,mode='work';
    const tin=T.door+.55+cfg.d,tout=T.waveEnd+cfg.d*.4;
    if(t<tin)return;
    if(t<T.enterEnd+cfg.d){const w=walkPath(t,tin,T.enterEnd+cfg.d,door,[cfg.tx,cfg.fy]);x=w[0];fy=w[1];ph=t*9;mode='walk'}
    else if(t<T.workEnd+cfg.d*.3){x=cfg.tx;fy=cfg.fy;mode='work'}
    else if(t<tout){x=cfg.tx;fy=cfg.fy;mode='wave'}
    else{const w=walkPath(t,tout,T.exitEnd+cfg.d,[cfg.tx,cfg.fy],[1240,1170]);x=w[0];fy=w[1];ph=t*9;mode='walk'}
    const s=cfg.s,o=Object.assign({s},OUT);o.torsoW=56*s;
    let P,extra=()=>{};
    if(mode==='walk'){P=walkPose(x,fy,ph,s,{m:'smile'});P.hL=[x-40*s-Math.sin(ph)*40*s,fy-HIPH*s+30*s]; if(id==='A'){P.hR=[x+60*s,fy-HIPH*s+10*s];extra=()=>{ // carry mop & bucket
        line([[x+70*s,fy-420*s],[x+110*s,fy+10]],9);mopHead(x+110*s,fy+30,0);bucket(x-120*s,fy+6,.8)}}
      else if(id==='B'){extra=()=>{line([[x+70*s,fy-380*s],[x+120*s,fy+10]],9);broomHead(x+120*s,fy+30,0)}}
      else{extra=()=>{spray(x+66*s,fy-HIPH*s+40*s,.3,.9)}}}
    else if(mode==='wave'){P=stand(x,fy,{s,fc:{m:'big',e:'happy'},hR:[x+80*s,fy-HIPH*s-40*s+Math.sin(t*14)*16*s],hL:[x-62*s,fy-HIPH*s+12*s]});}
    else if(id==='A'){const mx=cfg.tx+150*Math.sin((t-T.enterEnd)*3.2),hipy=fy-HIPH*s,lean=(mx-x)*.22;
      const head=[mx+60*s,fy+12],H1=[x+lean+50*s,hipy-20*s];P=stand(x,fy,{s,lean,fc:{m:'smile',e:'dot'},hR:H1,hL:V(H1,head,.3)});
      extra=()=>{const dx=H1[0]-head[0],dy=H1[1]-head[1],d=Math.hypot(dx,dy);line([head,[H1[0]+dx/d*60,H1[1]+dy/d*60]],9);mopHead(head[0],head[1]+4,0);const dr=Math.cos((t-T.enterEnd)*3.2)>0?-1:1;[0,1,2].forEach(i=>line([[head[0]+dr*(70+i*8),head[1]+i*14-10],[head[0]+dr*(120+i*16),head[1]+i*14-10]],4,C.ink,1))};}
    else if(id==='B'){const bx=cfg.tx+120*Math.sin((t-T.enterEnd)*3.6+1),hipy=fy-HIPH*s,lean=(bx-x)*.2;
      const head=[bx-70*s,fy+12],H1=[x+lean-40*s,hipy-20*s];P=stand(x,fy,{s,lean,fc:{m:'smile',e:'dot'},hR:V(H1,head,.3),hL:H1});
      extra=()=>{const dx=H1[0]-head[0],dy=H1[1]-head[1],d=Math.hypot(dx,dy);line([head,[H1[0]+dx/d*60,H1[1]+dy/d*60]],9);broomHead(head[0],head[1]+4,0);const dr=Math.cos((t-T.enterEnd)*3.6+1)>0?-1:1;[0,1,2].forEach(i=>line([[head[0]+dr*(66+i*8),head[1]+i*14-10],[head[0]+dr*(110+i*16),head[1]+i*14-10]],4,C.ink,1))}}
    else{const w=(t-T.enterEnd)*5,hy=fy-HIPH*s;const hand=[185+60*Math.sin(w),770+30*Math.cos(w)];P=stand(x,fy,{s,fc:{m:'smile',e:'dot'},hR:hand,hL:[x+40*s,hy+40*s],lean:-10});
      extra=()=>{cloth(hand[0]+6,hand[1]-4,.7,C.red);const q=(t*3)%1;if(q<.5){for(let i=0;i<4;i++){ell(x+60*s+q*90+i*8,hy+40*s-q*30*i,4,4,C.lblue,null,0,0,0)}}}}
    const R=person(P,o);extra();
    return R}
  return{dur:15.0,endAt:T.end,hits,
    cam:t=>{const z=1.42+.05*clamp(t/T.reveal),dy0=-60*z-10;if(t<T.reveal-.1)return[0,dy0,z];const u=ease((t-(T.reveal-.1))/.6),sc=lerp(z,1.5,u);return[0,lerp(dy0,160*(sc-1),u),sc]},
    draw(t){
      sceneBG();windowProp(90,600,230,250);frameProp(700,560,170,140,0);plant(70,1060,1.0);
      doorProp(930,600,130,460,ease((t-T.door)/.6)*(t<T.exitEnd+.6?1:Math.max(0,1-(t-T.exitEnd-.6)*3)));
      rugProp(540,1330,330,64,C.blue);
      // floor mess
      junk.forEach(j=>{const tc=j[5];if(t<tc){const f={shirt:()=>shirt(j[1],j[2],j[4],j[3],.5),sock:()=>sock(j[1],j[2],1,-.3),crumple:()=>crumple(j[1],j[2],1),cup:()=>cup(j[1],j[2],1)};f[j[0]]()}
        else if(t<tc+.4){const u=(t-tc)/.4;star(j[1],j[2]-u*30,34*Math.sin(u*Math.PI),C.yellow,u*3)}});
      // sofa, stool, man
      sofa(180,1100,720,C.red);stool(400,1040,280,100);
      const sip=t>T.reveal+.5?ease((t-T.reveal-.5)/.5):0,lift=(()=>{let l=0;[6.2,7.7].forEach(x=>{if(t>x&&t<x+.5)l=Math.sin((t-x)/.5*Math.PI)});return l})()*26;
      const rev=t>=T.reveal;
      const Pm={hip:[540,960],neck:[540,800],hL:rev?V([388,770],[470,960],ease((t-T.reveal)/.4)):[388,770],hR:rev?V([692,770],[650,985],ease((t-T.reveal)/.4)):[692,770],
        fL:[470,1034-lift],fR:[570,1034-lift],kL:[440,930-lift*.7],kR:[610,925-lift*.7],
        face:rev?(t<T.cap1?{e:'wide',m:'o',look:0}:{e:'happy',m:'big'}):{e:'dot',m:'smile'},legdir:[1,-1]};
      if(rev&&t>T.reveal+.5){const u=ease((t-T.reveal-.5)/.5);Pm.hR=V([650,985],[640,830],u)}
      person(Pm,{torso:'#dddddd',torsoW:98,sleeves:'#9c2f3a',sleeveW:36,longSleeves:true,pants:'#9c2f3a',legW:54,thighOnly:true,hair:'tuft',shoe:'#fff',fold:true});
      if(THEME!=='sketch')line([[500,935],[580,935]],8,C.yellow);   // robe belt
      const gy=(rev&&t>T.reveal+.5)?lerp(1040,835,ease((t-T.reveal-.5)/.5)):1040,gx=(rev&&t>T.reveal+.5)?lerp(670,640,ease((t-T.reveal-.5)/.5)):670;glass(gx,gy,1);
      // newspaper
      if(!rev){newspaper(540,705+Math.sin(t*1.6)*3,350,300,Math.sin(t*1.3)*.015)}
      else{const u=ease((t-T.reveal)/.7);if(u<1)newspaper(lerp(540,430,u),lerp(705,1130,u),350*(1-u*.3),300*(1-u*.3),u*1.1)}
      // cleaners
      ['C','A','B'].forEach(id=>drawCleaner(t,id));
      // fx
      if(t<T.door+.9)bubbleText('KNOCK KNOCK!',800,520,70,T.knock,t,C.ink,.06);if(t>T.door+.4&&t<5.4)banner('TEAM NEAT NAIJA',540,500,720,100,C.green,T.door+.9,t,'#fff',58);
      if(t>7.4&&t<10.4)sparkles(540,1320,900,320,t,12,7.4);
      if(t>7.8&&t<10.4){sparkles(205,720,260,250,t,6,7.9);sparkles(780,640,230,180,t,5,8.2)}
      if(t>T.reveal+.1&&t<T.cap1+2)sparkles(540,980,800,440,t,8,T.reveal+.1);
    },
    title(t){if(t>=T.cap1){const a=pop(t,T.cap1);ctx.save();ctx.translate(540,330);ctx.scale(a,a);ctx.rotate(-.03);txt('YOU RELAX.',0,0,128,C.ink,{stroke:C.paper,sw:22});ctx.restore();
      const b=pop(t,T.cap2);if(b>0){ctx.save();ctx.translate(540,470);ctx.scale(b,b);ctx.rotate(.03);txt('WE CLEAN.',0,0,148,C.green,{stroke:C.paper,sw:24});ctx.restore()}}}
  }})();
