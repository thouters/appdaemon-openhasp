import appdaemon.plugins.hass.hassapi as hass
from decimal import Decimal
import random
from datetime import timedelta, datetime
from hasshaspwidget import HassHaspWidget
from dataclasses import dataclass
from typing import List, Optional


@dataclass
class Dial:
    entity_name: str
    multiplier: float
    color: str
    complement: bool
    scale: int
    value: float
    @property
    def watts(self)->float:
        return self.value * self.multiplier
    @property
    def widget_value(self)->str:
        val = self.watts
        if self.complement:
            val = self.scale - val
        return str(val)

@dataclass
class ArcWidget:
    ids: List[int]
    sensors: List[Dial]

class PowerDial(HassHaspWidget):
    """
    This implements multicolor arcs each composed of dials.
    Suggested use:
    The first is from left to right, and will show grid use and solar
    The first is from right to left, and will show grid injection and battery charge power
    of these pairs, the one with the smallest value will be in the foreground
    """
    arcs: List[ArcWidget] = None

    @property
    def use_random_values(self):
        return self.args.get('use_random_values',False)


    def arc_color_topic(self, id_):
        return f"hasp/{self.device_topic}/command/p{self.page}b{id_}.line_color10"

    def arc_value_topic(self, id_):
        return f"hasp/{self.device_topic}/command/p{self.page}b{id_}.val"

    def recalculate(self):
        for arc in self.arcs:
            arc.sensors.sort(key= lambda x: x.watts if x.complement else -x.watts)

    def redraw(self):
        for arc in self.arcs:
            for widget_id, sensor in zip(arc.ids,arc.sensors):
                self.mqtt_publish(self.arc_value_topic(widget_id), sensor.widget_value)
                self.mqtt_publish(self.arc_color_topic(widget_id), sensor.color)

    def mqtt_publish(self, topic, payload):
        print(f"> {topic} = {payload}")
        self.call_service("mqtt/publish", topic=topic, payload=payload)

    def update(self, entity_name, attribute, old, new, cb_args):
        print(f"{entity_name}")
        for arc in self.arcs:
            for sensor in arc.sensors:
                if sensor.entity_name == entity_name:
                    sensor.value = float(new)
                if self.use_random_values:
                    sensor.value = ((sensor.scale/10)+(sensor.scale/10)*random.random()) / sensor.multiplier
        self.recalculate()
        self.redraw()

    def hass_subscribe(self):
        for arc in self.arcs:
            for sensor in arc.sensors:
                self.listen_state(self.update, sensor.entity_name)

    def initialize(self):
        HassHaspWidget.initialize(self)
        scale = int(self.args['scale'])
        self.arcs = []
        for arc in self.args['arcs']:
            complement = bool(arc.get('complement', False))
            sensors = [Dial(
                entity_name = sensor[0],
                multiplier= float(sensor[1]),
                color= sensor[2],
                complement= complement,
                scale = scale,
                value = 0) for sensor in arc['sensors']]
            self.arcs += [ ArcWidget(
                arc['ids'],
                sensors)]


        self.mqtt_subscribe()
        self.hass_subscribe()
        self.redraw()



