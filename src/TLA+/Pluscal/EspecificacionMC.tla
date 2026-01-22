----------------------- MODULE EspecificacionMC -----------------------
EXTENDS Integers, Sequences, TLC

CONSTANTS 
    MyId, OtherIds, MaxHist         

(* CONFIGURACIÓN LITE *)
ModelValues == 0..1       
Seqs == 0..1              
PossibleTypes == {7, 8}   

NullMsg == [type |-> 7, src |-> -1, seq |-> -1, target |-> -1, orderId |-> -1, tableId |-> -1]

Message == [
    type : PossibleTypes,
    src  : OtherIds \union {MyId},
    seq  : Seqs,
    target : OtherIds \union {MyId} \union {-1}, 
    orderId : ModelValues \union {-1},  
    tableId : ModelValues \union {-1}   
]

(* --algorithm MicrobitLogic
    variables
        history = << >>;              
        pendingOrder = -1;            
        pendingTable = -1;            
        screen = "HAPPY";             
        sound = "OFF";
        last_forwarded = NullMsg; 

    process MainLoop = "Main"
    variable 
        incomingMsg = NullMsg,
        msgKey = <<0,0,0>>,
        isForMe = FALSE; 
    begin
        Loop:
            while TRUE do
                either
                    ReceiveRadio:
                        with m \in Message do
                            incomingMsg := m;
                            msgKey := <<incomingMsg.type, incomingMsg.src, incomingMsg.seq>>;
                            if \A i \in 1..Len(history) : history[i] /= msgKey then
                                if Len(history) >= MaxHist then history := Tail(Append(history, msgKey));
                                else history := Append(history, msgKey); end if;
                                
                                if incomingMsg.type = 7 /\ incomingMsg.target = MyId then
                                    isForMe := TRUE; pendingOrder := incomingMsg.orderId; pendingTable := incomingMsg.tableId;
                                    screen := "NOTIFY_DIAMOND"; sound := "DING_DONG";
                                elsif incomingMsg.type = 8 /\ pendingOrder /= -1 /\ incomingMsg.orderId = pendingOrder then
                                    isForMe := TRUE; pendingOrder := -1; pendingTable := -1;
                                    screen := "YES_CHECK"; sound := "OFF";
                                else isForMe := FALSE; end if;
                                
                                if incomingMsg.src /= MyId then
                                    if (incomingMsg.type = 7 /\ isForMe = FALSE) \/ (incomingMsg.type = 8) then
                                        last_forwarded := incomingMsg;
                                    end if;
                                end if;
                            else skip; end if;
                        end with;
                or
                    Timeout:
                        if pendingOrder /= -1 then sound := "JUMP_UP_ALARM"; screen := "ALERT_!"; 
                        else screen := "HAPPY"; sound := "OFF"; end if;
                or
                    PressB:
                        screen := "SHOW_MY_ID";
                end either;
                
                UpdateDisplay:
                    if pendingOrder /= -1 then screen := "ALERT_!";
                    elsif screen \notin {"YES_CHECK", "SHOW_MY_ID"} then screen := "HAPPY"; end if;
            end while;
    end process;
end algorithm; *)
\* BEGIN TRANSLATION (chksum(pcal) = "39572af0" /\ chksum(tla) = "35ceb0c5")
VARIABLES history, pendingOrder, pendingTable, screen, sound, last_forwarded, 
          pc, incomingMsg, msgKey, isForMe

vars == << history, pendingOrder, pendingTable, screen, sound, last_forwarded, 
           pc, incomingMsg, msgKey, isForMe >>

ProcSet == {"Main"}

Init == (* Global variables *)
        /\ history = << >>
        /\ pendingOrder = -1
        /\ pendingTable = -1
        /\ screen = "HAPPY"
        /\ sound = "OFF"
        /\ last_forwarded = NullMsg
        (* Process MainLoop *)
        /\ incomingMsg = NullMsg
        /\ msgKey = <<0,0,0>>
        /\ isForMe = FALSE
        /\ pc = [self \in ProcSet |-> "Loop"]

Loop == /\ pc["Main"] = "Loop"
        /\ \/ /\ pc' = [pc EXCEPT !["Main"] = "ReceiveRadio"]
           \/ /\ pc' = [pc EXCEPT !["Main"] = "Timeout"]
           \/ /\ pc' = [pc EXCEPT !["Main"] = "PressB"]
        /\ UNCHANGED << history, pendingOrder, pendingTable, screen, sound, 
                        last_forwarded, incomingMsg, msgKey, isForMe >>

UpdateDisplay == /\ pc["Main"] = "UpdateDisplay"
                 /\ IF pendingOrder /= -1
                       THEN /\ screen' = "ALERT_!"
                       ELSE /\ IF screen \notin {"YES_CHECK", "SHOW_MY_ID"}
                                  THEN /\ screen' = "HAPPY"
                                  ELSE /\ TRUE
                                       /\ UNCHANGED screen
                 /\ pc' = [pc EXCEPT !["Main"] = "Loop"]
                 /\ UNCHANGED << history, pendingOrder, pendingTable, sound, 
                                 last_forwarded, incomingMsg, msgKey, isForMe >>

ReceiveRadio == /\ pc["Main"] = "ReceiveRadio"
                /\ \E m \in Message:
                     /\ incomingMsg' = m
                     /\ msgKey' = <<incomingMsg'.type, incomingMsg'.src, incomingMsg'.seq>>
                     /\ IF \A i \in 1..Len(history) : history[i] /= msgKey'
                           THEN /\ IF Len(history) >= MaxHist
                                      THEN /\ history' = Tail(Append(history, msgKey'))
                                      ELSE /\ history' = Append(history, msgKey')
                                /\ IF incomingMsg'.type = 7 /\ incomingMsg'.target = MyId
                                      THEN /\ isForMe' = TRUE
                                           /\ pendingOrder' = incomingMsg'.orderId
                                           /\ pendingTable' = incomingMsg'.tableId
                                           /\ screen' = "NOTIFY_DIAMOND"
                                           /\ sound' = "DING_DONG"
                                      ELSE /\ IF incomingMsg'.type = 8 /\ pendingOrder /= -1 /\ incomingMsg'.orderId = pendingOrder
                                                 THEN /\ isForMe' = TRUE
                                                      /\ pendingOrder' = -1
                                                      /\ pendingTable' = -1
                                                      /\ screen' = "YES_CHECK"
                                                      /\ sound' = "OFF"
                                                 ELSE /\ isForMe' = FALSE
                                                      /\ UNCHANGED << pendingOrder, 
                                                                      pendingTable, 
                                                                      screen, 
                                                                      sound >>
                                /\ IF incomingMsg'.src /= MyId
                                      THEN /\ IF (incomingMsg'.type = 7 /\ isForMe' = FALSE) \/ (incomingMsg'.type = 8)
                                                 THEN /\ last_forwarded' = incomingMsg'
                                                 ELSE /\ TRUE
                                                      /\ UNCHANGED last_forwarded
                                      ELSE /\ TRUE
                                           /\ UNCHANGED last_forwarded
                           ELSE /\ TRUE
                                /\ UNCHANGED << history, pendingOrder, 
                                                pendingTable, screen, sound, 
                                                last_forwarded, isForMe >>
                /\ pc' = [pc EXCEPT !["Main"] = "UpdateDisplay"]

Timeout == /\ pc["Main"] = "Timeout"
           /\ IF pendingOrder /= -1
                 THEN /\ sound' = "JUMP_UP_ALARM"
                      /\ screen' = "ALERT_!"
                 ELSE /\ screen' = "HAPPY"
                      /\ sound' = "OFF"
           /\ pc' = [pc EXCEPT !["Main"] = "UpdateDisplay"]
           /\ UNCHANGED << history, pendingOrder, pendingTable, last_forwarded, 
                           incomingMsg, msgKey, isForMe >>

PressB == /\ pc["Main"] = "PressB"
          /\ screen' = "SHOW_MY_ID"
          /\ pc' = [pc EXCEPT !["Main"] = "UpdateDisplay"]
          /\ UNCHANGED << history, pendingOrder, pendingTable, sound, 
                          last_forwarded, incomingMsg, msgKey, isForMe >>

MainLoop == Loop \/ UpdateDisplay \/ ReceiveRadio \/ Timeout \/ PressB

Next == MainLoop

Spec == Init /\ [][Next]_vars

\* END TRANSLATION 
\* END TRANSLATION 

TypeOK == 
    /\ pendingOrder \in ModelValues \union {-1}
    /\ screen \in {"HAPPY", "NOTIFY_DIAMOND", "YES_CHECK", "ALERT_!", "SHOW_MY_ID"}
    /\ Len(history) <= MaxHist

SafetyAlarm == (sound = "JUMP_UP_ALARM") => (pendingOrder /= -1)
NoSelfLoop == last_forwarded.src /= MyId
=============================================================================
