MHN (Multi-Hand Notation)
-------------------------

MHN is a 2D matrix of hand/throw pairs. Each row of the matrix is a list of
throws that a particular hand is to make in the juggling pattern. A column
corresponds to a time at which throws occur. The hand/throw pair tells the
hand the destination of the ball. It specifies the destination hand, which
could even be the same hand, and the destination time (obviously a future
time). It is up to the person controlling the hand to make the proper throw
to make this happen. Accurate throws are crucial to juggling. Here is an
example MHN for a 5-ball box:

[[ [1,2], [0,3] ],
 [ [1,3], [0,2] ]]

or the easier representation of the same MHN:

Row/Col  0  1
L        R2 L3
R        R3 L2

MHN+ (Multi-Hand Notation extended to support multiplexing)
--------------------------

MHN+ is a 3D matrix of hand/throw pairs. Instead of allowing only one ball
to be thrown at a time from a hand, multiple balls are allowed. This adds
a third dimension to the matrix called multiplex slot. For example, suppose
you are holding two balls in one hand. Then the MHN+ matrix would be

[[[ [0,1], [0,1] ]]]

Row/Col  0
R        R1
         R1

The matrix elements are still (row, t) pairs. Jugglers generally don't make
the distinction of which multiplex slot the throw is directed.

If you hold two balls in each hand, another row may be used to represent the
other (right) hand:

[[[ [0,1], [0,1] ]],
 [[ [1,1], [1,1] ]]]

The simplified form shows multiplex slots as extra rows for each hand
in the same column.

Row/Col  0
L        L1
         L1
R        R1
         R1

Now suppose you juggle all four balls in a synchronized fountain.

[[[ [0,2], [0,0] ]],
 [[ [1,2], [1,0] ]]]

The extra multiplex slot that has hand/throw pairs with 0 throw-height can
be discarded now. That makes sense because this is no longer a multiplex
pattern, so there should be no need for multiplex slots.

[[[ [0,2] ]],
 [[ [1,2] ]]]

Row/Col  0
L        L2
R        R2

Phases, Rows, and Hands
-----------------------

So what if you juggle four balls in an asynchronous fountain? In this pattern,
your hands never throw at the same time, they alternate throws. How is this
going to be notated? We could insert those ugly zero-throw-height pairs if
forced to represent each hand with a row. But this is not only ugly, it is
wasteful. We are all for simplification here. So what if the pattern consists
of just one row and this row now corresponds to both hands. The two hands
share the row (alternating each column) and agree on which hand goes first.
Naturally, the destination hand becomes a function of time as well as
the row, so it is a bit harder to figure out how to make each throw.
But look how simple our pattern becomes now!

[[[ [0,4] ]]]   (with 2 phases)

Row/Col  0
A        A4

Yes, we changed the 2's to a single 4. It would be very hard to juggle this
pattern with only one hand. Thankfully, God gave us two. 
This is a simple of example of a multi-phase pattern, in this case there are
two phases, one for each hand. But if you juggle with someone else, you now
have a total of four hands and could have four phases.  Or, if you like you
can have three phases. You just have to agree on an order and then figure out
where each throw must go to execute the pattern. Oh, the possibilities!

A fun 16-club passing pattern with five jugglers can be represented as

[[ [[0,19]], [[0,15]], [[0,15]], [[0,15]] ]] (with 10 phases)

Row/Col  0  1  2  3
A        19 15 15 15

The five jugglers stand at the corners of a five-pointed star.
The order of hands is clockwise, every other juggler, while alternating R/L.
That means the first pass (19) is thrown as a double to the 2nd juggler on
the passers right (or you could say the 3rd juggler on the passer's left).
That juggler seeing the incoming double then passes a double (19) to the
2nd juggler on his right, and so on. All jugglers are doing a 4 count with
the pass being a double.

I anticipate you might have some questions about this, because it is rather
confusing. Let's denote the 5 jugglers themselves by number: A0, A1, A2, A3,
and A4 and imagine them in position looking similar to this:

    A2  A3
    
  A1      A4
  
      A0

Then let's denote each juggler's right hand with an R suffix and
left hand with an L suffix. Our hand sequence is defined as A0R, A2L, A4R, A1L,
A3R, A0L, A2R, A4L, A1R, A3L, which repeats indefinitely or more likely until
there is a collision. Now let's see, if A0R throws a 19, then it must go +4
into the hand sequence since 19 mod 5 = 4. The sequence is A0,A2,A4,A1,A3 so +4
goes to A3. But which hand of A3 does it go to? Since 19 is odd it must go
to the other hand (L), since we alternate R,L,.. That means the first throw
(19) is a pass from A0R to A3L.

A0R throws a double to A3L

But how high is 19 exactly, how do we figure
out that it should be a "double"? To answer that question let's consider the
self throw (15), which we define to be a "single". For an individual juggling
3 clubs (single spin) the throw-height is 3. But we've divided time up by a
factor of 5 giving us 5x the beats, so we divide by 5 to normalize the
throw-heights per individual. Thus, 15/5 = 3 and 19/5 = 3.8. We round 3.8 up
to 4, giving the "double" answer. Our double-spin height might be a little bit
too high, but it's close enough. Surprisingly, this pattern works very well,
even with 16 clubs flying in a tight space!

The next 3 throws are 15, 15, 15, they all turn out to be self-throws.
A2L throws a single to A2R
A4R throws a single to A4L
A1L throws a single to A1R

Then we start the next cycle, so the next throw (19) is a pass.

A3R throws a double pass to A1L

But what does each juggler do? It turns out they do a four count,
[19, 15, 15, 15] and always pass a double to the same juggler. It works
out this way because 5 mod 4 = 1, meaning a juggler always proceeds to
the next throw in the sequence. So it just so happens that the pattern
sequence [19, 15, 15, 15] also describes the throws of each juggler.

One more note.. in practice no juggler starts with a self-throw. Each
juggler waits until he sees the first incoming double has been thrown
to him before making his first double pass (19). It is similar to the
traditional 2-person 7-club pattern, except that your pass should occur
slightly earlier for best results.

Representing a slow-fast pattern using MHN
------------------------------------------

Consider the simple 3 count versus 4 count slow-fast pattern with 2 jugglers, A
and B. A is slow, passing in a 3 count (pass, self, self). B is fast, passing
in a 4 count (pass, self, self, self). B must go fast enough and A must go slow
enough that their passes synchronize. To represent this in MHN we'll need to
calculate the minimum required common beats, i.e. the LCM of all the counts.
LCM(3,4) = 12. So the MHN matrix has 12 beats or columns and 2 rows, with the
understanding that hands alternate R/L. We'll use shorthand MHN this time.

[[ B9,  0,   0,   0,   A12, 0,   0,   0,   A12,  0,   0,   0],
 [ A12, 0,   0,   B9,  0,   0,   B9,  0,   0,    B9,  0,   0]]

We use 0 to indicate no-throw beats. These beats are very fast, so we will
naturally have lots of no-throw beats in between throws. Notice that only
the first throws, which are passes, are synchronized. The shorthand MHN
labels rows A, B, C, etc. representing throw-sites. In this case, the throw-
sites A and B represent jugglers A and B with R/L alternating hands. So
B9 would be the same as (1,9) in MHN and 0 is the same as (0,0) or (1,0) in
MHN, depending on the row. Notice that the throw-heights become very large
due to the much faster beats. Juggler A's throw-height of 12 is just thrown
as a slow or lofty single, or it could be a double. Juggler B's throw-height
of 9 is just thrown as a fast single.

Permuting Jugglers' Roles
-------------------------

Consider the 3-juggler, period=12 pattern that rotates roles. Jugglers
form a triangle and for the first throw (verbalized as "12"), each
juggler passes to the juggler on his right. The next beat is verbalized
as "1", matching our MHN column index. Players all do selves on this beat.
The beats proceed, "2", "3", up to "11" with passes as shown in the MHN
below. I show the column indexes here and the jugglers A, B, and C.

      0   1   2   3   4   5   6   7   8   9   10  11
A  [[ B3, A3, A3, C3, B3, A3, C3, A3, B3, C3, A3, A3 ],
B   [ C3, B3, B3, B3, A3, B3, B3, B3, A3, B3, B3, B3 ],
C   [ A3, C3, C3, A3, C3, C3, A3, C3, C3, A3, C3, C3 ]]

Notice that B passes on a 4 count, making a total of 3 passes per period.
C passes on a 3 count, making a total of 4 passes per period.
A has the hardest role as he must remember to pass to B and C at the
correct beats (0, 3, 4, 6, 8, and 9). For the next period the jugglers
stay in place, but the roles rotate: C takes on role A, B takes on role C,
and A takes on role B.

Because it rotates roles, the MHN would have 12*3 = 36 columns. That is far
too many columns! We need to find a way to describe how the jugglers'
roles (i.e. MHN rows) are permuted. So in this case it is a simple cyclic
permutation.

[B, C, A]

meaning A->B, B->C, C->A. A pattern viewer could use this information
rather than needing 36 rows of MHN.

There are many passing patterns that permute roles like this:
the weave, Tresfoil, Bruno's nightmare, rotating 2-ct, 3-ct feed,
rotating Y, and the feast, just to name a few.

Moving Patterns
---------------
In the last example, the jugglers remained in formation, not moving. But
in so-called moving passing patterns, the jugglers move around. Sometimes
they exchange positions and roles. So beyond the MHN notation, we need to
describe the juggler/hand movements as well, and this needs to be repeatable
along with permuting roles. Next, we will see an example of
notating/defining a moving passing pattern called Tresfoil.

Tresfoil
--------
(Fig 1)  (Fig 2)  (Fig 3)
  A        A        C
  C        D        D
B   D    B   C    A   B

Row/Col 
A  B3  C3  D3  C3  B3
B  A3  B3  B3  B3  A3
C  C3  A3  C3  A3  C3
D  D3  D3  A3  D3  D3

Fig 1 shows the starting formation with A feeding B, C, and D.
When A finishes exchanging passes with D, C starts moving to his right,
so A leads C a little with his pass to C. At the same time, D is moving
to the center and turning around to face C, who will be the next feeder.
The final pass of the cycle is with B. At this point C and D have swapped
positions and A, D, and B are facing C (Fig 2). Fig 3 rotates the camera
view to show the new feeder at the top so you can clearly see the
permutation of roles, [C, A, D, B] from Fig 1 to Fig 3. Note that A and B
remain in the same positions, but merely turn to face C, the next feeder.
A juggling viewer would use the same MHN pattern for the next cycle, and
the roles permutation, [C, A, D, B] and the 120 degree rotation of the
jugglers' physical locations. So for the first column where feeder A
exchanges passes with B, this would translate to C exchanging passes with
A. Juggler D in Fig 3 would follow the exact same movement as C in Fig 1 and
B in Fig 3 would follow the same movement as D in Fig 1. That is to say
in Fig 3, D and B would swap positions. The viewer would of course have
to undo the 120 degree rotation. For the following cycle, the permutation
of roles would applied twice and so would the 120 deg rotation (giving a
240 deg rotation). This would continue ad infinitum.

Once the jugglers' movements are entered for the 5 beats in the MHN matrix,
the viewer has all the information necessary to show a continuing Tresfoil
passing pattern. It takes a lot of beats for the pattern to actually
return to Fig 1. How many beats exactly is a good question, left as an
exercise to the reader.

