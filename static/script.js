const canvas = document.getElementById('board');
const ctx = canvas.getContext('2d');
const N = 5;
const DOT = 10;
const MARGIN = 40;
const CELL = (canvas.width - 2*MARGIN) / N;

let state = null;
let lastSuggestion = null;

function dotX(c){ return MARGIN + c*CELL; }
function dotY(r){ return MARGIN + r*CELL; }

async function fetchState() {
  try {
    const res = await fetch('/api/state');
    const data = await res.json();
    state = data.state;
  } catch (error) {
    console.error('Error fetching state:', error);
    document.getElementById('msg').textContent = 'Error connecting to server';
  }
}

async function newGame() {
  try {
    const res = await fetch('/api/new', {method:'POST'});
    const data = await res.json();
    state = data.state;
    lastSuggestion = null;
    document.getElementById('msg').textContent = 'New game started!';
    draw();
  } catch (error) {
    console.error('Error starting new game:', error);
    document.getElementById('msg').textContent = 'Error starting new game';
  }
}

function draw() {
  if (!state) return;
  
  ctx.clearRect(0,0,canvas.width, canvas.height);
  
  // Dots
  ctx.fillStyle = '#333';
  for (let r=0;r<=N;r++) {
    for (let c=0;c<=N;c++){
      ctx.beginPath(); 
      ctx.arc(dotX(c), dotY(r), DOT/2, 0, Math.PI*2); 
      ctx.fill();
    }
  }
  
  // Edges
  ctx.lineWidth = 6; 
  ctx.lineCap='round';
  
  // Horizontal edges
  for (let r=0;r<=N;r++) {
    for (let c=0;c<N;c++){
      if (state.H[r][c]) {
        ctx.strokeStyle='#1565c0';
        ctx.beginPath(); 
        ctx.moveTo(dotX(c), dotY(r)); 
        ctx.lineTo(dotX(c+1), dotY(r)); 
        ctx.stroke();
      }
    }
  }
  
  // Vertical edges
  for (let r=0;r<N;r++) {
    for (let c=0;c<=N;c++){
      if (state.V[r][c]) {
        ctx.strokeStyle='#2e7d32';
        ctx.beginPath(); 
        ctx.moveTo(dotX(c), dotY(r)); 
        ctx.lineTo(dotX(c), dotY(r+1)); 
        ctx.stroke();
      }
    }
  }
  
  // Suggestion highlight
  if (lastSuggestion) {
    ctx.strokeStyle = '#ff6f00';
    ctx.lineWidth = 4;
    if (lastSuggestion.type === 'H') {
      const {r,c} = lastSuggestion;
      ctx.beginPath(); 
      ctx.moveTo(dotX(c), dotY(r)); 
      ctx.lineTo(dotX(c+1), dotY(r)); 
      ctx.stroke();
    } else {
      const {r,c} = lastSuggestion;
      ctx.beginPath(); 
      ctx.moveTo(dotX(c), dotY(r)); 
      ctx.lineTo(dotX(c), dotY(r+1)); 
      ctx.stroke();
    }
  }
  
  // Update UI
  document.getElementById('turn').textContent = state.turn === 0 ? 'Blue' : 'Green';
  document.getElementById('score').textContent = `Blue ${state.score[0]} — Green ${state.score[1]}`;
}

function pointSegDist(px,py,x1,y1,x2,y2){
  const vx = x2-x1, vy = y2-y1;
  const wx = px-x1, wy = py-y1;
  const t = Math.max(0, Math.min(1, (vx*wx+vy*wy)/(vx*vx+vy*vy)));
  const dx = x1 + t*vx - px, dy = y1 + t*vy - py;
  return Math.hypot(dx,dy);
}

canvas.addEventListener('click', async (e) => {
  if (!state) return;
  
  const rect = canvas.getBoundingClientRect();
  const x = e.clientX - rect.left, y = e.clientY - rect.top;
  let best = null, bestDist = 1e9;

  // Horizontal candidates
  for (let r=0;r<=N;r++) {
    for (let c=0;c<N;c++){
      const x1 = dotX(c), y1 = dotY(r), x2 = dotX(c+1), y2 = y1;
      const dist = pointSegDist(x,y,x1,y1,x2,y2);
      if (!state.H[r][c] && dist < bestDist) { 
        best = {type:'H', r, c}; 
        bestDist = dist; 
      }
    }
  }
  
  // Vertical candidates
  for (let r=0;r<N;r++) {
    for (let c=0;c<=N;c++){
      const x1 = dotX(c), y1 = dotY(r), x2 = x1, y2 = dotY(r+1);
      const dist = pointSegDist(x,y,x1,y1,x2,y2);
      if (!state.V[r][c] && dist < bestDist) { 
        best = {type:'V', r, c}; 
        bestDist = dist; 
      }
    }
  }
  
  if (!best || bestDist > 15) return;

  try {
    const res = await fetch('/api/move', {
      method:'POST', 
      headers:{'Content-Type':'application/json'},
      body: JSON.stringify(best)
    });
    
    if (!res.ok) {
      const err = await res.json().catch(()=>({error:'error'}));
      document.getElementById('msg').textContent = err.error || 'Illegal move';
      return;
    }
    
    const data = await res.json();
    state = data.state;
    lastSuggestion = null;
    document.getElementById('msg').textContent = `Played ${best.type} (${best.r},${best.c})`;
    draw();
  } catch (error) {
    console.error('Error making move:', error);
    document.getElementById('msg').textContent = 'Error making move';
  }
});

document.getElementById('new').onclick = newGame;

document.getElementById('ai_suggest').onclick = async () => {
  document.getElementById('msg').textContent = 'AI thinking...';
  try {
    const res = await fetch('/api/best-move', {method:'POST'});
    const data = await res.json();
    if (data.move) {
      lastSuggestion = data.move;
      document.getElementById('msg').textContent = `Suggest: ${data.move.type} (${data.move.r},${data.move.c})`;
    } else {
      lastSuggestion = null;
      document.getElementById('msg').textContent = 'No move available';
    }
    draw();
  } catch (error) {
    console.error('Error getting AI suggestion:', error);
    document.getElementById('msg').textContent = 'Error getting AI suggestion';
  }
};

document.getElementById('ai_play').onclick = async () => {
  document.getElementById('msg').textContent = 'AI moving...';
  try {
    const res = await fetch('/api/ai-move', {method:'POST'});
    const data = await res.json();
    state = data.state;
    lastSuggestion = null;
    document.getElementById('msg').textContent = data.move ? 
      `AI played ${data.move.type} (${data.move.r},${data.move.c})` : 
      'AI had no move';
    draw();
  } catch (error) {
    console.error('Error with AI move:', error);
    document.getElementById('msg').textContent = 'Error with AI move';
  }
};

// Initialize
(async function(){
  await fetchState();
  if (!state) {
    await newGame(); 
  } else {
    draw();
  }
})();

