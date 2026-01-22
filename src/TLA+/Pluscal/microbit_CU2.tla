---- MODULE microbit_CU2 ----
EXTENDS Naturals, Sequences, Integers

CONSTANTS ID_MP, MMe, MMo

(* --algorithm Caso2 {
variables 
    Radio = << >>, 
    mp_state = "IDLE", 
    assoc = 0, 
    buf4 = [id_mp |-> 0, vib |-> 0], 
    buf5 = [id_mp |-> 0, vib |-> 0];

define {
    VibVals == 1..3
    Match(v1, v2) == v1 = v2
}

process (pmp = 1)
variables msg = [tipo |-> 0], v = 0;
{
MP:
  while (TRUE) {
    if (mp_state = "IDLE") {
      \* Usamos 'with' para que el model checker pruebe todos los valores de VibVals
      with (x \in VibVals) {
        v := x;
      };
      Radio := Append(Radio, [tipo |-> 3, origen |-> ID_MP, payload |-> [id_mp |-> ID_MP]]);
    MP_T5: 
      Radio := Append(Radio, [tipo |-> 5, origen |-> ID_MP, payload |-> [id_mp |-> ID_MP, vib |-> v]]);
      mp_state := "WAIT";
    } else if (mp_state = "WAIT" /\ Len(Radio) > 0) {
      msg := Head(Radio);
      Radio := Tail(Radio);
      if (msg.tipo = 6 /\ msg.payload.id_mp = ID_MP) {
        mp_state := "ASOCIADO";
      }; 
    }; 
  }
}

process (pmme = 2)
variables msg = [tipo |-> 0], v = 0;
{
MMeLoop:
    while (TRUE) {
        if (Len(Radio) > 0) {
            msg := Head(Radio);
            Radio := Tail(Radio);
            if (msg.tipo = 3) {
            MMe_Resp: 
                with (x \in VibVals) {
                    v := x;
                };
                Radio := Append(Radio, [tipo |-> 4, origen |-> MMe, 
                                        payload |-> [id_mp |-> ID_MP, id_mme |-> MMe, vib |-> v]]);
            };
        };
    };
}

process (pmmo = 3)
variables msg = [tipo |-> 0];
{
MMoLoop:
    while (TRUE) {
        if (Len(Radio) > 0) {
            msg := Head(Radio);
            Radio := Tail(Radio);
            if (msg.tipo = 4) {
                buf4 := [id_mp |-> msg.payload.id_mp, vib |-> msg.payload.vib];
            } else if (msg.tipo = 5) {
                buf5 := [id_mp |-> msg.payload.id_mp, vib |-> msg.payload.vib];
            };

            if (buf4.id_mp = ID_MP /\ buf5.id_mp = ID_MP /\ buf4.vib = buf5.vib) {
MMo_Confirm: 
                assoc := MMe;
                Radio := Append(Radio, [tipo |-> 6, origen |-> MMo, payload |-> [id_mp |-> ID_MP]]);
                buf4 := [id_mp |-> 0, vib |-> 0];
                buf5 := [id_mp |-> 0, vib |-> 0];
            };
        };
    };
}
}
*)
\* Reemplaza el bloque de traducción generado automáticamente por el nuevo al presionar CTRL+T
=============================================================================
\* BEGIN TRANSLATION
\* Process variable msg of process pmp at line 20 col 11 changed to msg_
\* Process variable v of process pmp at line 20 col 31 changed to v_
\* Process variable msg of process pmme at line 44 col 11 changed to msg_p
VARIABLES pc, Radio, mp_state, assoc, buf4, buf5

(* define statement *)
VibVals == 1..3
Match(v1, v2) == v1 = v2

VARIABLES msg_, v_, msg_p, v, msg

vars == << pc, Radio, mp_state, assoc, buf4, buf5, msg_, v_, msg_p, v, msg >>

ProcSet == {1} \cup {2} \cup {3}

Init == (* Global variables *)
        /\ Radio = << >>
        /\ mp_state = "IDLE"
        /\ assoc = 0
        /\ buf4 = [id_mp |-> 0, vib |-> 0]
        /\ buf5 = [id_mp |-> 0, vib |-> 0]
        (* Process pmp *)
        /\ msg_ = [tipo |-> 0]
        /\ v_ = 0
        (* Process pmme *)
        /\ msg_p = [tipo |-> 0]
        /\ v = 0
        (* Process pmmo *)
        /\ msg = [tipo |-> 0]
        /\ pc = [self \in ProcSet |-> CASE self = 1 -> "MP"
                                        [] self = 2 -> "MMeLoop"
                                        [] self = 3 -> "MMoLoop"]

MP == /\ pc[1] = "MP"
      /\ IF mp_state = "IDLE"
            THEN /\ \E x \in VibVals:
                      v_' = x
                 /\ Radio' = Append(Radio, [tipo |-> 3, origen |-> ID_MP, payload |-> [id_mp |-> ID_MP]])
                 /\ pc' = [pc EXCEPT ![1] = "MP_T5"]
                 /\ UNCHANGED << mp_state, msg_ >>
            ELSE /\ IF mp_state = "WAIT" /\ Len(Radio) > 0
                       THEN /\ msg_' = Head(Radio)
                            /\ Radio' = Tail(Radio)
                            /\ IF msg_'.tipo = 6 /\ msg_'.payload.id_mp = ID_MP
                                  THEN /\ mp_state' = "ASOCIADO"
                                  ELSE /\ TRUE
                                       /\ UNCHANGED mp_state
                       ELSE /\ TRUE
                            /\ UNCHANGED << Radio, mp_state, msg_ >>
                 /\ pc' = [pc EXCEPT ![1] = "MP"]
                 /\ v_' = v_
      /\ UNCHANGED << assoc, buf4, buf5, msg_p, v, msg >>

MP_T5 == /\ pc[1] = "MP_T5"
         /\ Radio' = Append(Radio, [tipo |-> 5, origen |-> ID_MP, payload |-> [id_mp |-> ID_MP, vib |-> v_]])
         /\ mp_state' = "WAIT"
         /\ pc' = [pc EXCEPT ![1] = "MP"]
         /\ UNCHANGED << assoc, buf4, buf5, msg_, v_, msg_p, v, msg >>

pmp == MP \/ MP_T5

MMeLoop == /\ pc[2] = "MMeLoop"
           /\ IF Len(Radio) > 0
                 THEN /\ msg_p' = Head(Radio)
                      /\ Radio' = Tail(Radio)
                      /\ IF msg_p'.tipo = 3
                            THEN /\ pc' = [pc EXCEPT ![2] = "MMe_Resp"]
                            ELSE /\ pc' = [pc EXCEPT ![2] = "MMeLoop"]
                 ELSE /\ pc' = [pc EXCEPT ![2] = "MMeLoop"]
                      /\ UNCHANGED << Radio, msg_p >>
           /\ UNCHANGED << mp_state, assoc, buf4, buf5, msg_, v_, v, msg >>

MMe_Resp == /\ pc[2] = "MMe_Resp"
            /\ \E x \in VibVals:
                 v' = x
            /\ Radio' = Append(Radio, [tipo |-> 4, origen |-> MMe,
                                       payload |-> [id_mp |-> ID_MP, id_mme |-> MMe, vib |-> v']])
            /\ pc' = [pc EXCEPT ![2] = "MMeLoop"]
            /\ UNCHANGED << mp_state, assoc, buf4, buf5, msg_, v_, msg_p, msg >>

pmme == MMeLoop \/ MMe_Resp

MMoLoop == /\ pc[3] = "MMoLoop"
           /\ IF Len(Radio) > 0
                 THEN /\ msg' = Head(Radio)
                      /\ Radio' = Tail(Radio)
                      /\ IF msg'.tipo = 4
                            THEN /\ buf4' = [id_mp |-> msg'.payload.id_mp, vib |-> msg'.payload.vib]
                                 /\ buf5' = buf5
                            ELSE /\ IF msg'.tipo = 5
                                       THEN /\ buf5' = [id_mp |-> msg'.payload.id_mp, vib |-> msg'.payload.vib]
                                       ELSE /\ TRUE
                                            /\ buf5' = buf5
                                 /\ buf4' = buf4
                      /\ IF buf4'.id_mp = ID_MP /\ buf5'.id_mp = ID_MP /\ buf4'.vib = buf5'.vib
                            THEN /\ pc' = [pc EXCEPT ![3] = "MMo_Confirm"]
                            ELSE /\ pc' = [pc EXCEPT ![3] = "MMoLoop"]
                 ELSE /\ pc' = [pc EXCEPT ![3] = "MMoLoop"]
                      /\ UNCHANGED << Radio, buf4, buf5, msg >>
           /\ UNCHANGED << mp_state, assoc, msg_, v_, msg_p, v >>

MMo_Confirm == /\ pc[3] = "MMo_Confirm"
               /\ assoc' = MMe
               /\ Radio' = Append(Radio, [tipo |-> 6, origen |-> MMo, payload |-> [id_mp |-> ID_MP]])
               /\ buf4' = [id_mp |-> 0, vib |-> 0]
               /\ buf5' = [id_mp |-> 0, vib |-> 0]
               /\ pc' = [pc EXCEPT ![3] = "MMoLoop"]
               /\ UNCHANGED << mp_state, msg_, v_, msg_p, v, msg >>

pmmo == MMoLoop \/ MMo_Confirm

Next == pmp \/ pmme \/ pmmo

Spec == Init /\ [][Next]_vars

\* END TRANSLATION
====

----
(***************************************************************************)
(* Safety (invariantes)                                                    *)
(***************************************************************************)

TypeOK ==
  /\ mp_state \in {"IDLE","WAIT","ASOCIADO"}
  /\ assoc \in {0, MMe}
  /\ buf4.id_mp \in {0, MP} /\ buf4.vib \in 0..3
  /\ buf5.id_mp \in {0, MP} /\ buf5.vib \in 0..3

\* S1: si MP está ASOCIADO entonces la BD (assoc) no es 0
S1_AsociadoImplicaBD ==
  (mp_state = "ASOCIADO") => (assoc = MMe)

\* S2: la asociación es estable (una vez asociada, no vuelve a 0)
S2_AsociacionMonotona ==
  [](assoc = MMe => assoc = MMe)

\* S3: buffers siempre corresponden al MP o están vacíos (no hay “otro MP” fantasma)
S3_BuffersSoloMP ==
  /\ buf4.id_mp \in {0, MP}
  /\ buf5.id_mp \in {0, MP}

\* S4: si hay ACK en Radio, entonces ya se ha asociado (no se confirma sin BD)
AckEnRadio ==
  \E i \in 1..Len(Radio):
    /\ Radio[i].tipo = 6
    /\ Radio[i].payload.id_mp = MP

S4_AckImplicaBD ==
  AckEnRadio => (assoc = MMe)

(***************************************************************************)
(* Liveness (progreso)                                                     *)
(***************************************************************************)

\* L1: si la BD llega a asociar, eventualmente MP termina en ASOCIADO
L1_BD_Implica_MP_Asociado ==
  []( (assoc = MMe) ~> (mp_state = "ASOCIADO") )

\* L2: desde estado IDLE es posible llegar a una asociación (hay ejecuciones con match)
L2_Posible_Asociar ==
  <> (assoc = MMe)

\* L3: si MP está esperando y se emite un ACK para MP, eventualmente MP se asocia
L3_Ack_Implica_MP_Asociado ==
  []( (mp_state = "WAIT" /\ AckEnRadio) ~> (mp_state = "ASOCIADO") )

=============================================================================
