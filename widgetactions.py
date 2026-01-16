import appdaemon.plugins.hass.hassapi as hass
from decimal import Decimal
import json
import random
from datetime import timedelta, datetime
from hasshaspwidget import HassHaspWidget
from dataclasses import dataclass
from typing import List, Optional
from math import sin, cos, pi
import jinja2


class DropDownScripts(HassHaspWidget):
    """
    This implements multicolor arcs each composed of dials.
    Suggested use:
    The first is from left to right, and will show grid use and solar
    The first is from right to left, and will show grid injection and battery charge power
    of these pairs, the one with the smallest value will be in the foreground
    """

    @property
    def dropdown_id(self):
        return self.args['dropdown_id']

    @property
    def page(self):
        return int(self.args['page'])
    @property
    def start_button_id(self):
        return int(self.args['start_button_id'])

    @property
    def input_select_entity(self):
        return self.args['input_select_entity']
    @property
    def script_entity(self):
        return self.args['script_entity']
    @property
    def script_arguments(self):
        return self.args['script_arguments']

    @property
    def start_button_topic(self):
        return f"hasp/{self.device_topic}/state/p{self.page}b{self.start_button_id}"

    @property
    def dropdown_topic(self):
        return f"hasp/{self.device_topic}/state/p{self.page}b{self.dropdown_id}"

    @property
    def dropdown_options_topic(self):
        return f"hasp/{self.device_topic}/command/p{self.page}b{self.dropdown_id}.options"
    @property
    def dropdown_val_topic(self):
        return f"hasp/{self.device_topic}/command/p{self.page}b{self.dropdown_id}.val"


    def redraw(self):
        self.redraw_options()
        self.redraw_state()
    def redraw_state(self):
        self.mqtt_publish(self.dropdown_val_topic, self.dropdown_value)
    def redraw_options(self):
        self.mqtt_publish(self.dropdown_options_topic, self.dropdown_string)

    def mqtt_publish(self, topic, payload):
        #print(f"> {topic} = {payload}")
        self.call_service("mqtt/publish", topic=topic, payload=payload)

    def hass_options_changed(self, entity_name, attribute, old, new, cb_args):
        print(f"options> {new}")
        self.render_options(new)
        self.redraw_options()

    def hass_state_changed(self, entity_name, attribute, old, new, cb_args):
        print(f"hass val updated to {new}")
        self.render_state(new)
        self.redraw_state()

    def render_options(self, value):
        self.dropdown_options = value
        self.dropdown_string = "\n".join(value)

    def render_state(self, value):
        index = self.dropdown_options.index(value)
        print(f"setting index to {index} for {value}")
        self.dropdown_value = index

    def hass_subscribe(self):
        self.listen_state(self.hass_options_changed, self.input_select_entity, attribute="options")
        self.listen_state(self.hass_state_changed, self.input_select_entity, attribute="state")

        self.render_options(self.get_state(self.input_select_entity,attribute="options"))
        self.render_state(self.get_state(self.input_select_entity,attribute="state"))

    def cb_start_button(self, event, data, kwargs):
        payload = data.get('payload')
        if payload.startswith("{"):
            payload = json.loads(payload)
        if payload['event'] != "up":
            return
        print("START", self.script_arguments)
        environment = jinja2.Environment()
        def states(entity_):
            return self.get_state(entity_)
        args = dict()
        for k,v in self.script_arguments.items():
            template = environment.from_string(v)
            r = template.render(states=states)
            print(f"{v} => {r}")
            args[k] = r

        self.call_service("script/turn_on", entity_id=self.script_entity, variables=args)
    def hass_update_state(self, option_string):
        print(f"setting hass to {option_string}")
        self.call_service("input_select/select_option", entity_id=self.input_select_entity, option=option_string)

    def mqtt_dropdown_changed(self, event, data, kwargs):
        payload = data.get('payload')
        if payload.startswith("{"):
            payload = json.loads(payload)
        if  payload['event'] != "changed":
            return
        index = payload['val']
        self.dropdown_value = self.dropdown_options[index]
        self.hass_update_state(self.dropdown_value)


    def mqtt_subscribe(self):
        HassHaspWidget.mqtt_subscribe(self)
        self.mqtt.listen_event(self.cb_start_button, "MQTT_MESSAGE", topic=self.start_button_topic)
        self.mqtt.listen_event(self.mqtt_dropdown_changed, "MQTT_MESSAGE", topic=self.dropdown_topic)

    def initialize(self):
        HassHaspWidget.initialize(self)
        self.mqtt_subscribe()
        self.hass_subscribe()
        self.redraw()


