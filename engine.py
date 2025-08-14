import math, random, time

class Edge:
    def __init__(self, is_h, r, c):
        self.is_h = is_h
        self.r = r
        self.c = c
    
    def key(self):
        return (self.is_h, self.r, self.c)
    
    def to_dict(self):
        return {"type": "H" if self.is_h else "V", "r": self.r, "c": self.c}

class Board:
    def __init__(self, n=5):
        self.n = n
        self.h = [[False]*n for _ in range(n+1)]
        self.v = [[False]*(n+1) for _ in range(n)]
        self.scores = [0, 0]
        self.turn = 0
        self._history = [] # Stores (h, v, scores, turn) tuples

    def clone(self):
        b = Board(self.n)
        b.h = [row[:] for row in self.h]
        b.v = [row[:] for row in self.v]
        b.scores = self.scores[:]
        b.turn = self.turn
        b._history = [hist_item[:] for hist_item in self._history] # Deep copy history
        return b

    def in_bounds(self, m: Edge):
        if m.is_h:
            return 0 <= m.r <= self.n and 0 <= m.c < self.n
        return 0 <= m.r < self.n and 0 <= m.c <= self.n

    def is_taken(self, m: Edge):
        return self.h[m.r][m.c] if m.is_h else self.v[m.r][m.c]

    def legal_moves(self):
        moves = []
        for r in range(self.n+1):
            for c in range(self.n):
                if not self.h[r][c]:
                    moves.append(Edge(True, r, c))
        for r in range(self.n):
            for c in range(self.n+1):
                if not self.v[r][c]:
                    moves.append(Edge(False, r, c))
        return moves

    def apply_move(self, move: Edge):
        if not self.in_bounds(move):
            raise ValueError("out of bounds")
        if self.is_taken(move):
            raise ValueError("edge already taken")
        
        # Save current state to history before applying the move
        self._history.append((self.h, self.v, self.scores[:], self.turn))

        # Apply the move
        if move.is_h:
            self.h[move.r][move.c] = True
        else:
            self.v[move.r][move.c] = True
        
        # Check for completed boxes
        boxes = self.completed_by(move)
        if boxes > 0:
            self.scores[self.turn] += boxes
            # Player gets another turn when completing boxes
        else:
            # Switch turns only if no boxes were completed
            self.turn ^= 1

    def undo_move(self):
        if not self._history:
            raise ValueError("No moves to undo")
        
        # Restore previous state from history
        prev_h, prev_v, prev_scores, prev_turn = self._history.pop()
        self.h = [row[:] for row in prev_h]
        self.v = [row[:] for row in prev_v]
        self.scores = prev_scores[:]
        self.turn = prev_turn

    def completed_by(self, move: Edge):
        count = 0
        if move.is_h:
            r, c = move.r, move.c
            # Check box above this horizontal edge
            if r > 0 and self.h[r-1][c] and self.v[r-1][c] and self.v[r-1][c+1]:
                count += 1
            # Check box below this horizontal edge
            if r < self.n and self.h[r+1][c] and self.v[r][c] and self.v[r][c+1]:
                count += 1
        else:
            r, c = move.r, move.c
            # Check box to the left of this vertical edge
            if c > 0 and self.v[r][c-1] and self.h[r][c-1] and self.h[r+1][c-1]:
                count += 1
            # Check box to the right of this vertical edge
            if c < self.n and self.v[r][c+1] and self.h[r][c] and self.h[r+1][c]:
                count += 1
        return count

    def is_terminal(self):
        return all(all(row) for row in self.h) and all(all(row) for row in self.v)

    def result_for_player0(self):
        if self.scores[0] > self.scores[1]: 
            return 1.0
        if self.scores[0] < self.scores[1]: 
            return 0.0
        return 0.5

class Node:
    def __init__(self, state: Board, parent=None, move: Edge=None, root_player=0):
        self.state = state
        self.parent = parent
        self.move = move
        self.children = []
        self.untried_moves = state.legal_moves()
        self.visits = 0
        self.value_sum = 0.0   # expected value from root player 0 perspective
        self.root_player = root_player

    def select_child(self):
        # UCB1 with guard for zero visits
        logN = math.log(max(1, self.visits))
        def ucb(ch):
            if ch.visits == 0:
                return float("inf")
            mean = ch.value_sum / ch.visits
            return mean + 1.4142 * math.sqrt(logN / ch.visits)
        return max(self.children, key=ucb)

    def add_child(self, move: Edge, state: Board):
        child = Node(state, parent=self, move=move, root_player=self.root_player)
        # remove by value
        for i, m in enumerate(self.untried_moves):
            if m.key() == move.key():
                del self.untried_moves[i]
                break
        self.children.append(child)
        return child

    def update(self, value):
        self.visits += 1
        self.value_sum += value

def mcts(root_state: Board, time_limit=1.0):
    if not root_state.legal_moves():
        return None
        
    root = Node(root_state.clone(), root_player=0)  # value from player 0 perspective
    end_time = time.time() + time_limit

    while time.time() < end_time:
        node = root
        state = root_state.clone()

        # Selection
        while not node.untried_moves and node.children:
            node = node.select_child()
            state.apply_move(node.move)

        # Expansion
        if node.untried_moves:
            m = random.choice(node.untried_moves)
            state.apply_move(m)
            node = node.add_child(m, state.clone())

        # Simulation (uniform random; can be replaced with heuristics later)
        while not state.is_terminal():
            moves = state.legal_moves()
            if not moves:
                break
            state.apply_move(random.choice(moves))

        # Backprop: value from player 0 perspective
        value = state.result_for_player0()
        while node is not None:
            node.update(value)
            node = node.parent

    if not root.children:
        return None
    best = max(root.children, key=lambda c: c.visits)
    return best.move

#engine not working ==> the player switch is not perfect
