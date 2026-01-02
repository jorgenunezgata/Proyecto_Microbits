---- MODULE microbit_assoc ----
EXTENDS TLC

VARIABLES mpState, mmoState, msgType, msgMp

vars == << mpState, mmoState, msgType, msgMp >>

\* Estado inicial:
\* - MP desasociado
\* - MMo esperando
\* - No hay mensaje en el “aire”
Init ==
    /\ mpState = "desasociado"
    /\ mmoState = "esperando"
    /\ msgType = "none"
    /\ msgMp   = "ninguno"

\* Acción 1: el MP avisa que está desasociado
SendDesasociado ==
    /\ mpState = "desasociado"
    /\ msgType = "none"
    /\ mpState'  = mpState
    /\ mmoState' = mmoState
    /\ msgType'  = "DESASOCIADO"
    /\ msgMp'    = "MP"

\* Acción 2: el mostrador recibe el aviso y responde con MP_PEDIDO
ResponderMostrador ==
    /\ mmoState = "esperando"
    /\ msgType  = "DESASOCIADO"
    /\ msgMp    = "MP"
    /\ mpState'  = mpState
    /\ mmoState' = "hecho"
    /\ msgType'  = "MP_PEDIDO"
    /\ msgMp'    = msgMp

\* Acción 3: el MP recibe la confirmación y pasa a asociado
AsociarMP ==
    /\ mpState = "desasociado"
    /\ msgType = "MP_PEDIDO"
    /\ msgMp   = "MP"
    /\ mpState'  = "asociado"
    /\ mmoState' = mmoState
    /\ msgType'  = msgType
    /\ msgMp'    = msgMp

Next ==
    \/ SendDesasociado
    \/ ResponderMostrador
    \/ AsociarMP


Spec ==
    Init /\ [][Next]_vars /\ WF_vars(Next)

TypeOK ==
    /\ mpState \in {"desasociado", "asociado"}
    /\ mmoState \in {"esperando", "hecho"}
    /\ msgType  \in {"none", "DESASOCIADO", "MP_PEDIDO"}
    /\ msgMp    \in {"ninguno", "MP"}

EventuallyAssociated ==
    <> (mpState = "asociado")

====
