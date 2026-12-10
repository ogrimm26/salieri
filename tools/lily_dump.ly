% LilyPond engraver that dumps every note and tie event (exact spelling and rational timing).
% Paste before \score and add  \context { \Voice \consists #dumper }  to its \layout block.
% Output lines:  N staff voice main grace dur notename alteration octave   |   T staff voice main grace
% Moments and durations are in whole notes; octave 0 = the octave of middle C (c').
#(define dump-port (open-output-file "events.txt"))
#(define (dumper context)
  (let ((staff (ly:context-find context 'Staff))
        (vid (hashq context 1000000)))
    (make-engraver
     (listeners
      ((note-event engraver event)
       (let* ((m (ly:context-current-moment context))
              (p (ly:event-property event 'pitch))
              (d (ly:event-property event 'duration)))
         (format dump-port "N ~a ~a ~a ~a ~a ~a ~a ~a\n"
                 (ly:context-id staff) vid
                 (ly:moment-main m) (ly:moment-grace m)
                 (ly:moment-main (ly:duration-length d))
                 (ly:pitch-notename p) (ly:pitch-alteration p) (ly:pitch-octave p))
         (force-output dump-port)))
      ((tie-event engraver event)
       (let ((m (ly:context-current-moment context)))
         (format dump-port "T ~a ~a ~a ~a\n" (ly:context-id staff) vid
                 (ly:moment-main m) (ly:moment-grace m))
         (force-output dump-port)))))))
