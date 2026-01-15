# state_controller.py

from dataclasses import dataclass, asdict
from typing import Dict, Optional, Any
import time


@dataclass
class TableState:
    table_id: int
    occupied: bool = False
    order_number: Optional[int] = None   # pedido mostrado en mesa
    id_mp: Optional[int] = None          # microbit del cliente asociado
    id_mme: int = 0                      # id lógico (usamos table_id por defecto)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class StateController:
    """
    Estado del sistema (en memoria).
    Luego esto se migra a BD sin tocar los endpoints.
    """

    def __init__(self, num_tables: int, primary_mc_id: int = 1111):
        self.num_tables = num_tables
        self.primary_mc_id = primary_mc_id

        # tables: table_id -> TableState
        self.tables: Dict[int, TableState] = {
            i: TableState(table_id=i, id_mme=i) for i in range(1, num_tables + 1)
        }

        # orders: order_number -> {"order_number":int, "id_mp":int|None, "status":str}
        self.orders: Dict[int, Dict[str, Any]] = {}

        # mp_to_order: id_mp -> order_number
        self.mp_to_order: Dict[int, int] = {}

        # mp_to_table: id_mp -> table_id
        self.mp_to_table: Dict[int, int] = {}

        # para debug / auditoría (luego va a BD)
        self.events = []

    # -------------------
    # Helpers / getters
    # -------------------
    def get_tables(self):
        return [self.tables[i].to_dict() for i in sorted(self.tables.keys())]

    # -------------------
    # Acciones UI
    # -------------------
    def occupy_table(self, table_id: int):
        self._require_table(table_id)
        t = self.tables[table_id]
        t.occupied = True
        return t.to_dict()

    def free_table(self, table_id: int):
        self._require_table(table_id)
        t = self.tables[table_id]
        if t.id_mp is not None:
            self.mp_to_table.pop(t.id_mp, None)
        t.occupied = False
        t.order_number = None
        t.id_mp = None
        return t.to_dict()

    def assign_order_to_mp(self, order_number: int, id_mp: int):
        self._require_positive(order_number, "order_number")
        self._require_positive(id_mp, "id_mp")

        self.orders.setdefault(order_number, {
            "order_number": order_number,
            "id_mp": None,
            "status": "CREATED"
        })

        self.orders[order_number]["id_mp"] = id_mp
        self.mp_to_order[id_mp] = order_number

        # si ese mp ya estaba sentado en mesa, reflejar pedido en mesa
        if id_mp in self.mp_to_table:
            table_id = self.mp_to_table[id_mp]
            t = self.tables[table_id]
            t.order_number = order_number
            t.occupied = True
            t.id_mp = id_mp

        return dict(self.orders[order_number])

    def detect_mp_on_table(self, id_mp: int, table_id: int):
        self._require_positive(id_mp, "id_mp")
        self._require_table(table_id)

        self.mp_to_table[id_mp] = table_id

        t = self.tables[table_id]
        t.occupied = True
        t.id_mp = id_mp

        if id_mp in self.mp_to_order:
            t.order_number = self.mp_to_order[id_mp]

        return t.to_dict()

    def mark_order_ready(self, order_number: int):
        self._require_positive(order_number, "order_number")

        if order_number not in self.orders:
            raise KeyError("order_not_found")

        self.orders[order_number]["status"] = "READY"
        id_mp = self.orders[order_number].get("id_mp")

        if not id_mp:
            # pedido existe pero no está asociado a MP
            return {
                "status": "error",
                "message": "pedido no asignado a ningún MP",
                "order_number": order_number
            }

        if id_mp not in self.mp_to_table:
            # aún sin mesa
            return {
                "status": "queued_waiting_for_table",
                "order_number": order_number,
                "id_mp": id_mp
            }

        table_id = self.mp_to_table[id_mp]
        id_mme = self.tables[table_id].id_mme

        # mensaje que habría que mandar a la cocina (tipo 7)
        radio_payload = {
            "type": 7,
            "id_mc": self.primary_mc_id,
            "id_mp": id_mp,
            "id_mme": id_mme
        }

        self.orders[order_number]["status"] = "SENT_TO_MC"

        return {
            "status": "sent_to_kitchen_device",
            "order_number": order_number,
            "id_mp": id_mp,
            "table_id": table_id,
            "id_mme": id_mme,
            "id_mc": self.primary_mc_id,
            "radio_payload": radio_payload
        }

    # -------------------
    # Eventos microbits (para Paso 3)
    # -------------------
    def ingest_event(self, evt: Dict[str, Any]):
        evt2 = dict(evt)
        evt2["ts"] = time.time()
        self.events.append(evt2)
        # acá después implementamos el “interpretar tipos”
        return evt2

    # -------------------
    # Validaciones
    # -------------------
    def _require_table(self, table_id: int):
        if table_id not in self.tables:
            raise KeyError("table_not_found")

    def _require_positive(self, value: int, field: str):
        if not isinstance(value, int) or value <= 0:
            raise ValueError(f"{field}_invalid")
