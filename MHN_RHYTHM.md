MHN Rhythm
----------

Just like rhythms in music, juggling patterns have a rhythm to them. In fact, many jugglers perform juggling routines to music, trying to match the musical rhythms. Juggling patterns do not have to conform to a steady monotonous unchanging beat. They can speed up or slow down by changing throw-heights. In a siteswap, a no-throw beat can be inserted to follow a slower note in the rhythm.

MHN itself does not naturally notate rhythms directly. A rhythm can be used to define when the catches must occur, since catches make a sound. A juggling pattern (MHN) can be applied to the valid sequence of times when catches must occur, rather than every beat. That is to say, the throw-heights will now represent an index to the rhythm's valid beats, rather than every beat.

Encoding the Rhythm in MHN
--------------------------

As you might suspect, given an input MHN applied to a rhythm, we can calculate a new MHN that encodes the rhythm directly. This new MHN uses the actual throw-heights, meaning the original definition of throw-height in terms of raw beats. This can be useful to inform jugglers of the actual throw-heights needed to effect the desired rhythm.

Example Rhythm
--------------

Let's look at an example rhythm:

Beats:   0  1  2  3  4  5  6  7  8  9 10 11 12 13 14 15
Rhythm:  2     2     1  1  1  2     2     2     1  1  1
MHN_In:  3     3     4  4  1  3     3     3     4  4  1
State:   1     2     3  1  2  2     3     1     2  3  1
MHN_Out: 5  0  4  0  5  6  1  6  0  5  0  4  0  5  6  1

The rhythm is defined by the sequence [2,2,1,1,1,2,2,2,1,1,1] which repeats with a period of 16 beats. It's a catchy rhythm that could easily be set to music if it isn't already. It's simple in that it only has fast (double-time) beats represented by 1 and slow beats represented by 2. The MHN_In is purposely created for this rhythm. Rather than all 3's, we use the [4,4,1] sub-sequence for the double-time beats, which is much easier to juggle than doing 3's for the double-time beats. The throw-height of 1 represents a "zip" from one hand to the other. This very naturally allows the juggler to perform catches at double-time. Note that the MHN_Out shows throw-heights ranging from 4 to 6 and then the throw-height of 1, as well as the no-throw beats which are represented by 0. The MHN_In 4's turn out to be about the same throw-height as the MHN_In 3's.

