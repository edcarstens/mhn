MHN State
---------

A state keeps track of the state of the objects at each beat, aka MHN column. A state for a specific MHN is a matrix that has
the same rows as the MHN, but often has more columns. A state cannot have more than M objects at one (column, row) position
in its matrix, where M is the maximum multiplex slots. The objects at column 1 in the state matrix have been caught and are
ready to be thrown.

Ground State
============

A state is a ground state if there are no columns in any given row with < M objects, except for possibly the last column.
As an example, for single row non-multiplex 4-ball siteswap patterns, the ground state is [1,1,1,1]. There is no other
ground state because there is only one row.

State Transitions
=================

Each throw described in the MHN, transitions to a new state. The throw adds an object to its destination in the state
matrix. If there is no room for another object at that destination, you know this is a collision and the pattern must
either be or illegal or perhaps the state was somehow corrupted. Otherwise, you add the object in to that destination
in the state matrix and then shift the state matrix down by one column.

As a simple example, consider the non-multiplex siteswap, [5,3,4] and let's assume we start at the ground state. Since we
only have one row, there is exactly one ground state for it: [1,1,1,1]. The first throw (5) takes us to the next state,
[1,1,1,0,1]. Because we now have column 4 with 0 and column 5 with 1, this is not ground state. It is called an excited
state. The second throw (3) takes us to [1,1,1,1] because it fills the 0 that was in column 4. Note that this took us
back to the ground state. The third throw (4) takes us to ground state again.

Now let's consider the 3-ball shower pattern denoted by siteswap, [5,1]. Let's see what happens if we try to start at
ground state, [1,1,1]. The first throw (5) takes us to [1,1,0,0,1]. The second throw (1) takes us to [2,0,0,1]. But
wait a minute. This is illegal because for this non-multiplex pattern 2 is too big. But [5,1] is a valid pattern, so
what went wrong?

It turns out that [5,1] does not start from ground state. In fact, it never touches ground state at all. Here is
it's state sequence:

[1,1,0,1] -(5)-> [1,0,1,0,1] -(1)-> [1,1,0,1] and so on

So it only touches two excited states, [1,1,0,1] and [1,0,1,0,1]. So how does a juggler doing a 3-ball cascade
transition to a 3-ball shower? The 3-ball cascade is very simple and always transitions back to ground state, [1,1,1].
We know we can't transition directly to the shower. Some startup transition state(s) are necessary to get there.
The [1,1,0,1] can be entered from ground state using throw (4). After that, [5,1] can be repeated. So a good
startup sequence for the 3-ball shower is [4]. The 5-ball shower is called an excited state pattern because it
does not ever transition through ground state.

Excited State Patterns
======================

Excited state patterns are patterns that never transition through ground state. Conversely, ground state patterns
are patterns that do transition through ground state. Excited state patterns require a startup throw sequence to
get from ground state to their beginning state. Then if one desires to return to ground state, an endup sequence is
required. There are usually many possible startup throw sequences that will work. An algorithm can be developed to
find one of them that minimizes throw heights.

