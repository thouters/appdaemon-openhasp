import appdaemon.plugins.hass.hassapi as hass
import json
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from datetime import timedelta, datetime
import mqttapi as mqtt


class Thermostat(hass.Hass, mqtt.Mqtt):
    @property
    def lwt(self):
        return f"hasp/{self.device_topic}/LWT"

    @property
    def mode_list(self):
        return self.args["mode_list"]
    @property
    def mode_start_id(self):
        return self.args['mode_start_id']
    @property
    def page(self):
        return self.args['page']
    @property
    def entity_id(self):
        return self.args['entity_id']

    @property
    def temp_setpoint_major(self):
        return self.args['temp_setpoint_major']
    @property
    def temp_setpoint_minor(self):
        return self.args['temp_setpoint_minor']
    @property
    def temp_actual(self):
        return self.args['temp_actual']
    @property
    def slider_range(self):
        return self.args['slider_range']
    @property
    def slider_id(self):
        return self.args['slider_id']
    @property
    def device_topic(self):
        return self.args['device_topic']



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


    def set_hvac(self, hvac_state):
        option_count = len(self.mode_list)
        button_states = ["0"] * option_count
        button_states[self.mode_list.index(hvac_state)] = 1
        for i in range(0,option_count):
            self.call_service("mqtt/publish", topic=f"hasp/{self.device_topic}/command/p{self.page}b{self.mode_start_id+i}.val", payload=button_states[i])

        if hvac_state == "cool":
            color_value = "#0000ff"
        elif hvac_state == "fan_only":
            color_value = "#00ff00"
        elif hvac_state == "off":
            color_value = "#444444"
        elif hvac_state == "heat":
            color_value = "#ff0000"
        self.call_service("mqtt/publish",
            topic=f"hasp/{self.device_topic}/command/p{self.page}b{self.slider_id}.line_color10",
            payload=f"{color_value}")

    def mqtt_subscribe(self):
        option_count = len(self.mode_list)
        for i in range(option_count):
            id = i + self.mode_start_id
            topic = f"hasp/{self.device_topic}/state/p{self.page}b{id}"
            self.mqtt.listen_event(self.mqtt_message_received_event, "MQTT_MESSAGE", topic=topic)
            self.log(f"subscribing to {topic}")
        self.mqtt.listen_event(self.mqtt_message_received_event, "MQTT_MESSAGE", topic=self.lwt)
        topic = f"hasp/{self.device_topic}/state/p{self.page}b{self.slider_id}"
        self.mqtt.listen_event(self.mqtt_message_received_event, "MQTT_MESSAGE", topic=topic)

    def mqtt_message_received_event(self, event, data, kwargs):
        #topic,message
        assert event == "MQTT_MESSAGE"
        self.log(f"hvac zolder MQTT {event} **{data}")
        topic = data.get("topic")
        payload = data.get('payload')
        if payload.startswith("{"):
            payload = json.loads(payload)

        if topic.startswith(f"hasp/{self.device_topic}/state/p{self.page}b"):
            button_id = int(topic.split(f"/p{self.page}b")[1])
            if payload['event'] == "up":
                if int(button_id) == self.slider_id:
                    val = payload['val']
                    print(f"slider {val}")
                    self.apply_slider(val)
                else:
                    val = payload['val']
                    print(f"button {button_id} to {val}")
                    index = button_id - self.mode_start_id
                    new_state = self.mode_list[index]
                    print(f"mode_list: {self.mode_list}")
                    print(f"new state: {new_state}")
                    self.call_service("climate/set_hvac_mode", entity_id=self.entity_id, hvac_mode=new_state)




    def update(self, entity, attribute, old, new, cb_args):
        if entity == self.entity_id:
            print(f"=> {attribute} {new}")
            if attribute == "state":
                self.set_hvac(new)
            if attribute == "temperature":
                print(f"temperature: {new}")
                if new is not None:
                    major = int(new)
                    print(f"temperature: {str(new)}")
                    minor = ".5" if str(new).endswith(".5") else ".0"
                    print(f"{Decimal(new)} - {Decimal(new) % Decimal(0.5)}")
                    self.call_service("mqtt/publish",
                        topic=f"hasp/{self.device_topic}/command/p{self.page}b{self.temp_setpoint_major}.text",
                        payload=f"{major}")
                    self.call_service("mqtt/publish",
                        topic=f"hasp/{self.device_topic}/command/p{self.page}b{self.temp_setpoint_minor}.text",
                        payload=f"{minor}")
                    self.update_slider(new)
            if attribute == "current_temperature":
                self.call_service("mqtt/publish",
                    topic=f"hasp/{self.device_topic}/command/p{self.page}b{self.temp_actual}.text",
                    payload=f"{new}°C")

    def update_slider(self, temp):
        scale = (self.slider_range[1] - self.slider_range[0]) * 2

        slider = (int(temp) - self.slider_range[0]) * 2
        print(f"t={temp} scale={scale} slider={slider} ")
        self.call_service("mqtt/publish",
            topic=f"hasp/{self.device_topic}/command/p{self.page}b{self.slider_id}.val",
            payload=f"{slider}")
    def apply_slider(self, val):
        temp = int(val)/2 + self.slider_range[0]
        print(f"t={temp} ")
        self.call_service("climate/set_temperature", entity_id=self.entity_id, temperature=temp)


    def initialize(self):
        self.db = {}
        self.mqtt = self.get_plugin_api("MQTT")

        assert self.mqtt is not None, f"MQTT is none!"

        self.mqtt_subscribe()

        #self.listen_state(self.update, self.entity_id)
        #self.update(self.entity_id, '', '', self.get_state(self.entity_id), None)
        for attribute_name in ("state", "temperature","current_temperature"):
            self.listen_state(self.update, self.entity_id, attribute=attribute_name)
            self.update(self.entity_id, attribute_name, '', self.get_state(self.entity_id,attribute=attribute_name), None)


