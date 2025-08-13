from flask import Flask, jsonify, request
from flask_cors import CORS
from engine import Board, Edge, mcts

app = Flask(__name__)
CORS(app)

# Single game (local)
game_state = Board(5)

@app.route("/")
def index():
    return '''<!doctype html>
<html>
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Dots and Boxes 5×5</title>
    <style>
      body { 
        font-family: system-ui, sans-serif; 
        margin: 0; 
        display: flex; 
        min-height: 100vh;
        flex-direction: column;
      }
      
      @media (min-width: 768px) {
        body { flex-direction: row; }
      }
      
      #left { 
        flex: 1; 
        display: flex; 
        align-items: center; 
        justify-content: center; 
        background: #fafafa; 
        padding: 20px;
      }
      
      #right { 
        width: 100%; 
        border-top: 1px solid #ddd; 
        padding: 12px; 
        background: white;
      }
      
      @media (min-width: 768px) {
        #right { 
          width: 320px; 
          border-top: none;
          border-left: 1px solid #ddd; 
        }
      }
      
      canvas { 
        background: #fff; 
        box-shadow: 0 2px 12px rgba(0,0,0,.1);
        max-width: 100%;
        height: auto;
      }
      
      button { 
        margin: 6px 0; 
        padding: 8px 16px;
        background: #007bff;
        color: white;
        border: none;
        border-radius: 4px;
        cursor: pointer;
      }
      
      button:hover {
        background: #0056b3;
      }
      
      .button-group {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
      }
      
      .status {
        margin: 8px 0;
        padding: 8px;
        background: #f8f9fa;
        border-radius: 4px;
      }
    </style>
  </head>
  <body>
    <div id="left">
      <canvas id="board" width="600" height="600"></canvas>
    </div>
    <div id="right">
      <h3>Dots and Boxes (5×5)</h3>
      <div class="button-group">
        <button id="new">New Game</button>
        <button id="ai_suggest">AI Suggest</button>
        <button id="ai_play">AI Move</button>
        <button id="undo">Undo</button>
      </div>
      <div class="status">
        <p>Turn: <span id="turn">Blue</span></p>
        <p>Score: <span id="score">Blue 0 — Green 0</span></p>
      </div>
      <p id="msg"></p>
    </div>
    <script>
const canvas = document.getElementById(\'board\');
const ctx = canvas.getContext(\'2d\');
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
    const res = await fetch(\'/api/state\');
    const data = await res.json();
    state = data.state;
  } catch (error) {
    console.error(\'Error fetching state:\', error);
    document.getElementById(\'msg\').textContent = \'Error connecting to server\';
  }
}

async function newGame() {
  try {
    const res = await fetch(\'/api/new\', {method:\'POST\'});
    const data = await res.json();
    state = data.state;
    lastSuggestion = null;
    document.getElementById(\'msg\').textContent = \'New game started!\';
    draw();
  } catch (error) {
    console.error(\'Error starting new game:\', error);
    document.getElementById(\'msg\').textContent = \'Error starting new game\';
  }
}

function draw() {
  if (!state) return;
  
  ctx.clearRect(0,0,canvas.width, canvas.height);
  
  // Dots
  ctx.fillStyle = \'#333\';
  for (let r=0;r<=N;r++) {
    for (let c=0;c<=N;c++){
      ctx.beginPath(); 
      ctx.arc(dotX(c), dotY(r), DOT/2, 0, Math.PI*2); 
      ctx.fill();
    }
  }
  
  // Edges
  ctx.lineWidth = 6; 
  ctx.lineCap=\'round\';
  
  // Horizontal edges
  for (let r=0;r<=N;r++) {
    for (let c=0;c<N;c++){
      if (state.H[r][c]) {
        ctx.strokeStyle=\'#1565c0\';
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
        ctx.strokeStyle=\'#2e7d32\';
        ctx.beginPath(); 
        ctx.moveTo(dotX(c), dotY(r)); 
        ctx.lineTo(dotX(c), dotY(r+1)); 
        ctx.stroke();
      }
    }
  }
  
  // Suggestion highlight
  if (lastSuggestion) {
    ctx.strokeStyle = \'#ff6f00\';
    ctx.lineWidth = 4;
    if (lastSuggestion.type === \'H\') {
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
  document.getElementById(\'turn\').textContent = state.turn === 0 ? \'Blue\' : \'Green\';
  document.getElementById(\'score\').textContent = `Blue ${state.score[0]} — Green ${state.score[1]}`;
}

async function undoMove() {
  try {
    const res = await fetch(\'/api/undo\', {method:\'POST\'});
    if (!res.ok) {
      const err = await res.json().catch(()=>({error:\'error\'}));
      document.getElementById(\'msg\').textContent = err.error || \'Failed to undo move\';
      return;
    }
    const data = await res.json();
    state = data.state;
    lastSuggestion = null;
    document.getElementById(\'msg\').textContent = \'Move undone!\';
    draw();
  } catch (error) {
    console.error(\'Error undoing move:\', error);
    document.getElementById(\'msg\').textContent = \'Error undoing move\';
  }
}

function pointSegDist(px,py,x1,y1,x2,y2){
  const vx = x2-x1, vy = y2-y1;
  const wx = px-x1, wy = py-y1;
  const t = Math.max(0, Math.min(1, (vx*wx+vy*wy)/(vx*vx+vy*vy)));
  const dx = x1 + t*vx - px, dy = y1 + t*vy - py;
  return Math.hypot(dx,dy);
}

canvas.addEventListener(\'click\', async (e) => {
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
        best = {type:\'H\', r, c}; 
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
        best = {type:\'V\', r, c}; 
        bestDist = dist; 
      }
    }
  }
  
  if (!best || bestDist > 15) return;

  try {
    const res = await fetch(\'/api/move\', {
      method:\'POST\', 
      headers:{\'Content-Type\':\'application/json\'},
      body: JSON.stringify(best)
    });
    
    if (!res.ok) {
      const err = await res.json().catch(()=>({error:\'error\'}));
      document.getElementById(\'msg\').textContent = err.error || \'Illegal move\';
      return;
    }
    
    const data = await res.json();
    state = data.state;
    lastSuggestion = null;
    document.getElementById(\'msg\').textContent = `Played ${best.type} (${best.r},${best.c})`;
    draw();
  } catch (error) {
    console.error(\'Error making move:\', error);
    document.getElementById(\'msg\').textContent = \'Error making move\';
  }
});

document.getElementById(\'new\').onclick = newGame;
document.getElementById(\'undo\').onclick = undoMove;

document.getElementById(\'ai_suggest\').onclick = async () => {
  document.getElementById(\'msg\').textContent = \'AI thinking...\';
  try {
    const res = await fetch(\'/api/best-move\', {method:\'POST\'});
    const data = await res.json();
    if (data.move) {
      lastSuggestion = data.move;
      document.getElementById(\'msg\').textContent = `Suggest: ${data.move.type} (${data.move.r},${data.move.c})`;
    } else {
      lastSuggestion = null;
      document.getElementById(\'msg\').textContent = \'No move available\';
    }
    draw();
  } catch (error) {
    console.error(\'Error getting AI suggestion:\', error);
    document.getElementById(\'msg\').textContent = \'Error getting AI suggestion\';
  }
};

document.getElementById(\'ai_play\').onclick = async () => {
  document.getElementById(\'msg\').textContent = \'AI moving...\';
  try {
    const res = await fetch(\'/api/ai-move\', {method:\'POST\'});
    const data = await res.json();
    state = data.state;
    lastSuggestion = null;
    document.getElementById(\'msg\').textContent = data.move ? 
      `AI played ${data.move.type} (${data.move.r},${data.move.c})` : 
      \'AI had no move\';
    draw();
  } catch (error) {
    console.error(\'Error with AI move:\', error);
    document.getElementById(\'msg\').textContent = \'Error with AI move\';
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
    </script>
  </body>
</html>'''

@app.route("/api/new", methods=["POST"])
def new_game():
    global game_state
    game_state = Board(5)
    return jsonify({"state": export_state()})

@app.route("/api/state", methods=["GET"])
def get_state():
    return jsonify({"state": export_state()})

@app.route("/api/move", methods=["POST"])
def player_move():
    global game_state
    data = request.get_json()
    move = Edge(data["type"] == "H", int(data["r"]), int(data["c"]))
    try:
        game_state.apply_move(move)
    except Exception as e:
        return jsonify({"error": str(e)}), 400
    return jsonify({"state": export_state()})

@app.route("/api/best-move", methods=["POST"])
def best_move():
    global game_state
    mv = mcts(game_state, time_limit=1.0)
    if mv is None:
        return jsonify({"move": None})
    return jsonify({"move": mv.to_dict()})

@app.route("/api/ai-move", methods=["POST"])
def ai_move():
    global game_state
    mv = mcts(game_state, time_limit=1.0)
    if mv is None:
        return jsonify({"state": export_state(), "move": None})
    game_state.apply_move(mv)
    return jsonify({"state": export_state(), "move": mv.to_dict()})

@app.route("/api/undo", methods=["POST"])
def undo():
    global game_state
    try:
        game_state.undo_move()
    except Exception as e:
        return jsonify({"error": str(e)}), 400
    return jsonify({"state": export_state()})

def export_state():
    return {"H": game_state.h, "V": game_state.v, "score": game_state.scores, "turn": game_state.turn}

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=3000, debug=True)


