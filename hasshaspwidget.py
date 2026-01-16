import appdaemon.plugins.hass.hassapi as hass
import json
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from datetime import timedelta, datetime
import mqttapi as mqtt
from abc import abstractmethod

class HassHaspWidget(hass.Hass, mqtt.Mqtt):
    @property
    def lwt(self):
        return f"hasp/{self.device_topic}/LWT"
    @property
    def page(self):
        return self.args['page']
    @property
    def device_topic(self):
        return self.args['device_topic']

    @abstractmethod
    def on_mqtt_received(self):
        pass
    @abstractmethod
    def redraw(self):
        pass

    def _mqtt_message_received_event(self, event, data, kwargs):
        #topic,message
        assert event == "MQTT_MESSAGE"
        self.log(f"MQTT {event} **{data}")
        topic = data.get("topic")
        payload = data.get('payload')
        if payload.startswith("{"):
            payload = json.loads(payload)

        print("MQTT", topic)
        if self.lwt in topic:
            self.redraw()

    def mqtt_subscribe(self):
        print(f"subscribing to {self.lwt}")
        self.mqtt.listen_event(self._mqtt_message_received_event, "MQTT_MESSAGE", topic=self.lwt)

    def initialize(self):
        self.mqtt = self.get_plugin_api("MQTT")
        assert self.mqtt is not None, f"MQTT is none!"
