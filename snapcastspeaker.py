import appdaemon.plugins.hass.hassapi as hass
import json
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from datetime import timedelta, datetime
import mqttapi as mqtt


class SnapcastSpeaker(hass.Hass, mqtt.Mqtt):
    @property
    def lwt(self):
        return f"hasp/{self.device_topic}/LWT"
    @property
    def source_list(self):
        return self.args["source_list"]
    @property
    def source_start_id(self):
        return self.args['source_start_id']
    @property
    def page(self):
        return self.args['page']
    @property
    def entity_id(self):
        return self.args['entity_id']
    @property
    def device_topic(self):
        return self.args['device_topic']
    @property
    def volume_up_button_id(self):
        return self.args.get("volume_up_button_id",None)
    @property
    def volume_down_button_id(self):
        return self.args.get("volume_down_button_id",None)


    def mqtt_message_received_event(self, event, data, kwargs):
        #topic,message
        assert event == "MQTT_MESSAGE"
        self.log(f"MQTT {event} **{data}")
        topic = data.get("topic")
        payload = data.get('payload')
        if payload.startswith("{"):
            payload = json.loads(payload)

        if "/LWT" in topic:
            self.update(self.entity_id, '', '', self.get_state(self.entity_id), None)

    def set_source(self, source_state):
        option_count = len(self.source_list)

        button_states = ["0"] * option_count
        if source_state in self.source_list:
            button_states[self.source_list.index(source_state)] = 1
        for i in range(0,option_count):
            self.call_service("mqtt/publish", topic=f"hasp/{self.device_topic}/command/p{self.page}b{self.source_start_id+i}.val", payload=button_states[i])

    def mqtt_subscribe_source(self):
        self.mqtt.listen_event(self.mqtt_message_received_event, "MQTT_MESSAGE", topic=self.lwt)

        option_count = len(self.source_list)
        for i in range(option_count):
            id_ = i + self.source_start_id
            topic = f"hasp/{self.device_topic}/state/p{self.page}b{id_}"
            self.mqtt.listen_event(self.source_mqtt_message_received_event, "MQTT_MESSAGE", topic=topic)
            self.log(f"subscribing to {topic}")

        if self.volume_up_button_id:
            topic = f"hasp/{self.device_topic}/state/p{self.page}b{self.volume_up_button_id}"
            self.mqtt.listen_event(self.source_mqtt_message_received_event, "MQTT_MESSAGE", topic=topic)
        if self.volume_down_button_id:
            topic = f"hasp/{self.device_topic}/state/p{self.page}b{self.volume_down_button_id}"
            self.mqtt.listen_event(self.source_mqtt_message_received_event, "MQTT_MESSAGE", topic=topic)



    def source_mqtt_message_received_event(self, event, data, kwargs):
        #topic,message
        assert event == "MQTT_MESSAGE"
        self.log(f"source zolder MQTT {event} **{data}")
        topic = data.get("topic")
        payload = data.get('payload')
        if payload.startswith("{"):
            payload = json.loads(payload)

        if topic.startswith(f"hasp/{self.device_topic}/state/p{self.page}b"):
            button_id = int(topic.split(f"/p{self.page}b")[1])
            if button_id == self.volume_up_button_id:
                hass.Hass.call_service(self,"script/volume_up", target_entity_id= self.entity_id)
            elif button_id == self.volume_down_button_id:
                hass.Hass.call_service(self,"script/volume_down", target_entity_id= self.entity_id)
            elif payload['event'] == "up":
                val = payload['val']
                print(f"button {button_id} to {val}")
                index = button_id - self.source_start_id
                new_state = self.source_list[index]
                print(f"new state: {new_state}")
                self.call_service("media_player/select_source", entity_id=self.entity_id, source=new_state)


    def update(self, entity, attribute, old, new, cb_args):
        if entity == self.entity_id:
            print(f"=> {attribute} {new}")
            if attribute == "source":
                self.set_source(new)

    def initialize(self):
        self.db = {}
        self.mqtt = self.get_plugin_api("MQTT")
        assert self.mqtt is not None, f"MQTT is none!"
        self.mqtt_subscribe_source()
        for attribute_name in ("source","volume_level","state"):
            self.listen_state(self.update, self.entity_id, attribute=attribute_name)
            self.update(self.entity_id, attribute_name, '', self.get_state(self.entity_id,attribute=attribute_name), None)
            print(f"... {self.entity_id} {attribute_name} {self.get_state(self.entity_id,attribute=attribute_name)}")


