import copy
import itertools
from collections import deque

class mhn_state:
    """
    state is a matrix with the same number of rows as the MHN.
    Each row is a list of columns representing future beats.
    There are typically more columns than in the MHN.
    In each column of each row is a list of up to muxMax ball ID's.
    An empty list here indicates no balls.
    """
    def __init__(self, rows=1, muxMax=1, state=None):
        if state:
            self.state = copy.deepcopy(state)
        else:  ## assign rows to empty lists
            self.state = []
            for r in range(rows):
                self.state.append([])
        self.muxMax = muxMax
        self.ball_id = self.nballs()
        if state:
            ball_ids = [
                ball_id
                for row in self.state
                for column in row
                for ball_id in column
            ]
            if ball_ids:
                numeric_ids = [ball_id for ball_id in ball_ids if isinstance(ball_id, int)]
                if numeric_ids:
                    self.ball_id = max(numeric_ids) + 1
        
    def shift_down(self):
        """
        Models one beat of time, shifting all balls down one beat
        and returning the list of "caught" balls.
        """
        n = [] # was 0
        nstate = []
        for row_st in self.state:
            if row_st:
                if row_st[0]:
                    n += row_st[0]  # list addition
                nstate.append(row_st[1:])
            else:
                nstate.append([])
        self.state = nstate
        return n

    def shift_up(self):
        """
        For reversing time in order to figure out
        a startup sequence to get to an excited
        state from ground state.
        """
        nstate = []
        for row_st in self.state:
            if row_st:
                nstate.append([[]] + row_st)
            else:
                nstate.append([])
        return mhn_state(state=nstate, muxMax=self.muxMax)

    def nballs(self):
        total = 0
        for x in self.state:
            total += sum([len(y) for y in x])
        #print(f"INFO - nballs={total}")
        return total
    
    def make_throws(self, throws):
        nstate = mhn_state(state=self.state, muxMax=self.muxMax) # make a copy
        nthrows = 0
        for source_row, z in enumerate(throws):
            source = nstate.state[source_row]
            for (row,h) in z:
                if h:
                    destination = nstate.state[row]
                    while h >= len(destination):
                        destination.append([])
                    if len(destination[h]) >= nstate.muxMax:
                        raise ValueError("Ball collision: destination slot is full")
                    if source and source[0]:
                        ball_id = source[0][0]
                        source[0] = source[0][1:]
                    else: ## create new ball
                        ball_id = nstate.ball_id
                        nstate.ball_id += 1
                        #print(f"INFO - Created ball {ball_id}")
                    destination[h].append(ball_id)
                    nthrows += 1
                    nstate.state[source_row] = source
                    nstate.state[row] = destination
        n = nstate.shift_down()
        assert (len(n) <= nthrows)
        #print(f"INFO -Number of balls = {nstate.nballs()}")
        #if len(n) == nthrows:
        #    print("INFO - Number of throws = number of objects")
        return nstate

    def is_ground_state(self):
        """
        Ground state is when all lowest height slots are filled,
        i.e. there are no incomplete slots, except maybe the last
        column, in each row.
        """
        for row in self.state:
            if any(len(slot) > self.muxMax for slot in row):
                return False
            if any(len(slot) < self.muxMax for slot in row[:-1]):
                return False
        return True
        
    def find_startup_throws(self):
        """Find a startup sequence by undoing throws from the target state."""
        state = mhn_state(state=self.state, muxMax=self.muxMax)
        reverse_beats = []

        while True:
            for row in state.state:
                while row and not row[-1]:
                    row.pop()
            if state.is_ground_state():
                break

            state = state.shift_up()
            last_throw = None
            for destination_row, row in enumerate(state.state):
                for height in range(len(row) - 1, 0, -1):
                    if row[height]:
                        if last_throw is None or height > last_throw[1]:
                            last_throw = (destination_row, height)
                        break

            if last_throw is None:
                return None

            destination_row, height = last_throw
            ball_id = state.state[destination_row][height].pop()
            source_row = destination_row
            state.state[source_row][0].append(ball_id)
            for row in state.state:
                while row and not row[-1]:
                    row.pop()

            beat = [[] for _ in state.state]
            beat[source_row].append([destination_row, height])
            reverse_beats.append(beat)

        startup_beats = list(reversed(reverse_beats))
        if len(self.state) == 1:
            return [beat[0] for beat in startup_beats]
        return startup_beats

    def find_endup_throws(self):
        """
        Find sequence of throws that transitions this state to ground state.
        Greedily fill the lowest non-trailing vacancies until ground state.
        """
        
        state = mhn_state(state=self.state, muxMax=self.muxMax)
        endup_throws = []
        seen_states = set()

        while True:
            for row in state.state:
                while row and not row[-1]:
                    row.pop()

            if state.is_ground_state():
                if len(self.state) == 1:
                    return [beat[0] for beat in endup_throws]
                return endup_throws

            key = tuple(
                tuple(len(slot) for slot in row)
                for row in state.state
            )
            if key in seen_states:
                return None
            seen_states.add(key)

            caught_counts = [
                len(row[0]) if row else 0
                for row in state.state
            ]
            throw_count = sum(caught_counts)
            if not throw_count:
                return None

            destinations = []
            for destination_row, row in enumerate(state.state):
                for height, slot in enumerate(row[1:], start=1):
                    if height == len(row) - 1:
                        break
                    for _ in range(self.muxMax - len(slot)):
                        destinations.append((height, destination_row))

            destinations.sort()
            layer = 0
            while len(destinations) < throw_count:
                for destination_row, row in enumerate(state.state):
                    height = max(len(row), 1) + layer
                    destinations.extend(
                        [(height, destination_row)] * self.muxMax
                    )
                layer += 1
            destinations.sort()
            destinations = destinations[:throw_count]

            throws = [[] for _ in state.state]
            destination_index = 0
            for source_row, count in enumerate(caught_counts):
                for _ in range(count):
                    height, destination_row = destinations[destination_index]
                    throws[source_row].append([destination_row, height])
                    destination_index += 1

            state = state.make_throws(throws)
            endup_throws.append(throws)
        
# testing
if (0):
    state = mhn_state(rows=1)
    print(state.state)
    state1 = state.make_throws([[[0,5]]])
    print(f"state1={state1.state}")
    state2 = state1.make_throws([[[0,1]]])
    print(f"state2={state2.state}")
    state3 = state2.make_throws([[[0,5]]])
    print(f"state3={state3.state}")
    state4 = state3.make_throws([[[0,1]]])
    print(f"state4={state4.state}")
    state5 = state4.make_throws([[[0,5]]])
    print(f"state5={state5.state}")
    state6 = state5.make_throws([[[0,1]]])
    print(f"state6={state6.state}")
