import copy

class mhn_state:
    def __init__(self, rows=1, state=None):
        if state:
            self.state = copy.deepcopy(state)
        else:
            self.state = []
            for r in range(rows):
                self.state.append([])
        
    def shift_down(self):
        n = 0
        nstate = []
        for row_st in self.state:
            if row_st:
                n += row_st[0]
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
        
    def nballs(self):
        return sum([sum(x) for x in self.state])
    
    def make_throws(self, throws):
        nstate = mhn_state(state=self.state) # make a copy
        nthrows = 0
        for z in throws:
            for (row,h) in z:
                if h:
                    #print(f"row={row}")
                    x = nstate.state[row]
                    while h > (len(x)-1):
                        x.append(0)
                    x[h] += 1
                    nthrows += 1
                    nstate.state[row] = x
        n = nstate.shift_down()
        assert (n <= nthrows)
        #print(f"INFO -Number of balls = {nstate.nballs()}")
        #if n == nthrows:
        #    print("INFO - Number of throws = number of objects")
        return nstate
        
# testing
if (0):
    state = mhn_state(rows=1)
    print(state.state)
    state1 = state.make_throws([[0,5]])
    print(f"state1={state1.state}")
    state2 = state1.make_throws([[0,1]])
    print(f"state2={state2.state}")
    state3 = state2.make_throws([[0,5]])
    print(f"state3={state3.state}")
    state4 = state3.make_throws([[0,1]])
    print(f"state4={state4.state}")
    state5 = state4.make_throws([[0,5]])
    print(f"state5={state5.state}")
    state6 = state5.make_throws([[0,1]])
    print(f"state6={state6.state}")

