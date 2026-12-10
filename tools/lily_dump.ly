% LilyPond engraver that dumps notes, ties and performance markings with exact spelling and
% rational timing. Paste before \score and add  \context { \Voice \consists #dumper }  to its
% \layout block.
%
% Moments and durations are in whole notes; octave 0 = the octave of middle C (c').
% Every line starts with a record type, then  staff voice main grace :
%   N staff voice main grace dur notename alteration octave   note
%   T staff voice main grace                                  tie (starts on this note)
%   D staff voice main grace "text"                           absolute dynamic (\p, \fz ...)
%   H staff voice main grace cresc|decresc|stop dir           hairpin; dir -1 = start, 1 = stop
%                                                             (\! is a stop of either kind)
%   S staff voice main grace slur|phrasing dir                slur; dir -1 = start, 1 = stop
%   P staff voice main grace dir                              sustain pedal; -1 = down, 1 = up
%   X staff voice main grace "dynamic part" "text part"       text script (\markup): dynamics
%                                                             written as \dynamic inside a
%                                                             markup are split off
%   A staff voice main grace name                             articulation (staccato, accent...)
#(define dump-port (open-output-file "events.txt"))

#(define (markup-dynamics m)
  "Strings of every \\dynamic inside markup M."
  (cond ((and (pair? m) (procedure? (car m)) (eq? (car m) dynamic-markup))
         (list (markup->string m)))
        ((and (pair? m) (procedure? (car m))) (append-map markup-dynamics (cdr m)))
        ((pair? m) (append-map markup-dynamics m))
        (else '())))

#(define (markup-text m)
  "Text of markup M without its \\dynamic parts."
  (cond ((string? m) (list m))
        ((and (pair? m) (procedure? (car m)) (eq? (car m) dynamic-markup)) '())
        ((and (pair? m) (procedure? (car m))) (append-map markup-text (cdr m)))
        ((pair? m) (append-map markup-text m))
        (else '())))

#(define (dumper context)
  (let ((staff (ly:context-find context 'Staff))
        (vid (hashq context 1000000)))
    (define (head tag)
      (let ((m (ly:context-current-moment context)))
        (format dump-port "~a ~a ~a ~a ~a" tag (ly:context-id staff) vid
                (ly:moment-main m) (ly:moment-grace m))))
    (define (dir ev)
      (let ((d (ly:event-property ev 'span-direction)))
        (if (number? d) d 0)))
    (make-engraver
     (listeners
      ((note-event engraver event)
       (let ((p (ly:event-property event 'pitch))
             (d (ly:event-property event 'duration)))
         (head "N")
         (format dump-port " ~a ~a ~a ~a\n"
                 (ly:moment-main (ly:duration-length d))
                 (ly:pitch-notename p) (ly:pitch-alteration p) (ly:pitch-octave p))
         (force-output dump-port)))
      ((tie-event engraver event)
       (head "T") (newline dump-port) (force-output dump-port))
      ((absolute-dynamic-event engraver event)
       (head "D") (format dump-port " ~s\n" (ly:event-property event 'text))
       (force-output dump-port))
      ((crescendo-event engraver event)
       (head "H")
       (format dump-port " ~a ~a\n" (if (= (dir event) 1) "stop" "cresc") (dir event))
       (force-output dump-port))
      ((decrescendo-event engraver event)
       (head "H")
       (format dump-port " ~a ~a\n" (if (= (dir event) 1) "stop" "decresc") (dir event))
       (force-output dump-port))
      ((slur-event engraver event)
       (head "S") (format dump-port " slur ~a\n" (dir event)) (force-output dump-port))
      ((phrasing-slur-event engraver event)
       (head "S") (format dump-port " phrasing ~a\n" (dir event)) (force-output dump-port))
      ((sustain-event engraver event)
       (head "P") (format dump-port " ~a\n" (dir event)) (force-output dump-port))
      ((text-script-event engraver event)
       (let ((m (ly:event-property event 'text)))
         (head "X")
         (format dump-port " ~s ~s\n"
                 (string-join (markup-dynamics m) " ")
                 (string-join (markup-text m) " "))
         (force-output dump-port)))
      ((articulation-event engraver event)
       (head "A")
       (format dump-port " ~a\n" (ly:event-property event 'articulation-type))
       (force-output dump-port))))))
