
(() => {
 const widget=document.querySelector('#chatbot'), toggle=document.querySelector('#chatToggle'), panel=document.querySelector('#chatPanel');
 const close=document.querySelector('#chatClose'), fresh=document.querySelector('#chatNew'), form=document.querySelector('#chatForm'), input=document.querySelector('#chatInput');
 const log=document.querySelector('#chatMessages'), sendButton=document.querySelector('#chatSend'), language=document.querySelector('#chatLanguage'), count=document.querySelector('#chatCount');
 let conversationId=null, pending=false;
 const fullScreenButton=document.createElement('button');
 fullScreenButton.type='button';fullScreenButton.className='chat-head-btn chat-fullscreen-btn';fullScreenButton.textContent='⛶';
 const fullScreenLabels={kn:{'Expand chatbot':'ಚಾಟ್‌ಬಾಟ್ ಅನ್ನು ಪೂರ್ಣ ಪರದೆಗೆ ವಿಸ್ತರಿಸಿ','Exit full screen':'ಪೂರ್ಣ ಪರದೆಯಿಂದ ಹೊರಬನ್ನಿ'},hi:{'Expand chatbot':'चैटबॉट को पूर्ण स्क्रीन में खोलें','Exit full screen':'पूर्ण स्क्रीन से बाहर आएँ'}};
 const chatLabel=key=>window.CyberShieldI18n?.t(key)||fullScreenLabels[localStorage.getItem('cybershield-language')]?.[key]||key;
 let fullScreen=false;
 function updateFullScreenLabel(){const label=chatLabel(fullScreen?'Exit full screen':'Expand chatbot');fullScreenButton.title=label;fullScreenButton.setAttribute('aria-label',label);fullScreenButton.setAttribute('aria-pressed',String(fullScreen));}
 function setFullScreen(open){fullScreen=Boolean(open);widget.classList.toggle('is-fullscreen',fullScreen);document.body.classList.toggle('chat-fullscreen-open',fullScreen);updateFullScreenLabel();}
 updateFullScreenLabel();
 panel.querySelector('.chat-header').insertBefore(fullScreenButton,close);
 fullScreenButton.addEventListener('click',()=>setFullScreen(!fullScreen));
 document.addEventListener('keydown',event=>{if(event.key==='Escape'&&fullScreen)setFullScreen(false)});
 window.addEventListener('cybershield:languagechange',updateFullScreenLabel);


 const uid=()=>crypto.randomUUID();

 const welcome=()=>`<div class="chat-welcome"><p>Hello! I'm CyberShield AI, your personal Cyber Safety Assistant.</p><p>Have a question about an online scam, suspicious message, digital fraud or cybersecurity? I'm here to help.</p><p>Ask me anything!</p><div class="chat-prompts"><button type="button" data-prompt="How can I identify a phishing message?">How can I identify a phishing message?</button><button type="button" data-prompt="What should I do if someone threatens me with digital arrest?">What should I do about a digital arrest threat?</button><button type="button" data-prompt="Is it safe to share my OTP?">Is it safe to share my OTP?</button><button type="button" data-prompt="How do I identify a malicious application?">How do I identify a malicious app?</button><button type="button" data-prompt="How does CyberShield detect scams?">How does CyberShield detect scams?</button></div></div>`;

 const scrollBottom=()=>{log.scrollTop=log.scrollHeight};

 function show(open){
  if(!open)setFullScreen(false);
  panel.hidden=!open;
  widget.classList.toggle('is-open',open);
  toggle.setAttribute('aria-expanded',String(open));
  if(open)input.focus();
 }

 function inline(parent,text){
  const pattern=/\*\*([^*]+)\*\*|\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)|(https?:\/\/[^\s<]+)/g;
  let last=0,match;

  while((match=pattern.exec(text))){
   parent.append(document.createTextNode(text.slice(last,match.index)));

   if(match[1]){
    const strong=document.createElement('strong');
    strong.textContent=match[1];
    parent.append(strong);
   } else {
    const raw=match[3]||match[4],label=match[2]||raw;

    try{
     const url=new URL(raw);

     if(url.protocol==='http:'||url.protocol==='https:'){
      const link=document.createElement('a');
      link.href=url.href;
      link.target='_blank';
      link.rel='noopener noreferrer';
      link.textContent=label;
      parent.append(link);
     } else {
      parent.append(document.createTextNode(match[0]));
     }
    }catch{
     parent.append(document.createTextNode(match[0]));
    }
   }

   last=pattern.lastIndex;
  }

  parent.append(document.createTextNode(text.slice(last)));
 }

 function renderMarkdown(container,text){
  let paragraph=[],list=null,listType='';

  const flushParagraph=()=>{
   if(!paragraph.length)return;
   const p=document.createElement('p');
   inline(p,paragraph.join(' '));
   container.append(p);
   paragraph=[];
  };

  const closeList=()=>{
   if(list){
    container.append(list);
    list=null;
    listType='';
   }
  };

  for(const line of String(text||'').split(/\r?\n/)){
   const heading=line.match(/^(#{1,3})\s+(.+)$/);
   const bullet=line.match(/^\s*[-*]\s+(.+)$/);
   const number=line.match(/^\s*\d+[.)]\s+(.+)$/);

   if(!line.trim()){
    flushParagraph();
    closeList();
    continue;
   }

   if(heading){
    flushParagraph();
    closeList();
    const h=document.createElement(`h${heading[1].length}`);
    inline(h,heading[2]);
    container.append(h);
    continue;
   }

   if(bullet||number){
    flushParagraph();
    const type=bullet?'ul':'ol';

    if(!list||listType!==type){
     closeList();
     list=document.createElement(type);
     listType=type;
    }

    const li=document.createElement('li');
    inline(li,(bullet||number)[1]);
    list.append(li);
    continue;
   }

   closeList();
   paragraph.push(line.trim());
  }

  flushParagraph();
  closeList();
 }

 function row(role,label){
  const wrap=document.createElement('div');
  wrap.className=`chat-row ${role}`;

  const meta=document.createElement('div');
  meta.className='chat-meta';
  meta.textContent=label;

  const bubble=document.createElement('div');
  bubble.className='chat-bubble';

  wrap.append(meta,bubble);
  log.append(wrap);

  return{wrap,bubble};
 }

 function addUser(text){
  const {bubble}=row('user','You');
  bubble.textContent=text;
  scrollBottom();
 }

 function addAssistant(text,source,notice){
  const {bubble}=row('assistant',source==='groq'?'CyberShield AI · Groq':'CyberShield AI · Local guidance');

  if(notice){
   const n=document.createElement('div');
   n.className='chat-notice';
   n.textContent=notice;
   bubble.append(n);
  }

  renderMarkdown(bubble,text);
  scrollBottom();
 }

 function addTyping(){
  const {wrap,bubble}=row('assistant','CyberShield AI is thinking');
  bubble.classList.add('chat-typing');
  bubble.innerHTML='<i></i><i></i><i></i>';
  scrollBottom();
  return wrap;
 }

 function addError(message,text,requestId){
  const {bubble}=row('assistant','Could not get a reply');

  const detail=document.createElement('div');
  detail.className='chat-error';
  detail.textContent=message;
  bubble.append(detail);

  const retry=document.createElement('button');
  retry.className='chat-retry';
  retry.type='button';
  retry.textContent='Retry';
  retry.onclick=()=>sendChat(text,requestId,true);
  bubble.append(retry);

  scrollBottom();
 }

 async function sendChat(text,requestId=uid(),alreadyShown=false){
  const clean=String(text||'').trim();
  if(!clean||pending)return;

  if(!alreadyShown)addUser(clean);

  pending=true;
  sendButton.disabled=true;
  input.disabled=true;

  const typing=addTyping();

  try{
   const context=window.cyberShieldChatContext
    ?JSON.parse(JSON.stringify(window.cyberShieldChatContext))
    :undefined;

   const result=await api('/chat',json({
    message:clean,
    language:language.value,
    conversation_id:conversationId||undefined,
    request_id:requestId,
    context
   }),90000);

   conversationId=result.conversation_id;
   typing.remove();
   addAssistant(result.response,result.source,result.notice);

  }catch(error){
   typing.remove();
   addError(error.message,clean,requestId);

  }finally{
   pending=false;
   sendButton.disabled=false;
   input.disabled=false;
   input.focus();
  }
 }

 toggle.addEventListener('click',()=>show(true));
 close.addEventListener('click',()=>show(false));

 log.addEventListener('click',event=>{
  const prompt=event.target.closest('[data-prompt]');
  if(!prompt)return;

  input.value=prompt.dataset.prompt;
  count.textContent=`${input.value.length} / 4000`;
  input.focus();
 });

 input.addEventListener('input',()=>{
  count.textContent=`${input.value.length} / 4000`;
 });

 input.addEventListener('keydown',event=>{
  if(event.key==='Enter'&&!event.shiftKey){
   event.preventDefault();
   form.requestSubmit();
  }
 });

 form.addEventListener('submit',event=>{
  event.preventDefault();

  const text=input.value.trim();
  if(!text||pending)return;

  input.value='';
  count.textContent='0 / 4000';
  sendChat(text);
 });

 fresh.addEventListener('click',async()=>{
  if(pending){
   toast('Wait for the current reply before starting a new conversation.');
   return;
  }

  const oldId=conversationId;
  conversationId=null;
  log.innerHTML=welcome();

  if(oldId){
   try{
    await api('/chat/reset',json({conversation_id:oldId}));
   }catch(error){
    toast(`Chat cleared on this screen; server history could not be cleared: ${error.message}`);
   }
  }

  input.focus();
 });

 // Load chat history from the configured Render backend.
 const API_BASE=(window.CYBERSHIELD_API_BASE||`${location.origin}/api`).replace(/\/$/,'');

 fetch(`${API_BASE}/chat/history`,{
  method:'GET',
  credentials:'include'
 })
 .then(response=>response.ok?response.json():[])
 .then(items=>{
  if(!items.length)return;

  log.innerHTML='';

  items.forEach(item=>
   item.role==='user'
    ?addUser(item.content)
    :addAssistant(item.content,'groq')
  );
 })
 .catch(error=>{
  console.error('Could not load chat history:',error);
 });

})();
