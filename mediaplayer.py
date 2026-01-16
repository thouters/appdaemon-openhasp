import re
import json
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from datetime import timedelta, datetime
import appdaemon.plugins.hass.hassapi as hass
import mqttapi as mqtt
from hasshaspwidget import HassHaspWidget

class MediaPlayer(HassHaspWidget):
    @property
    def entity_id(self):
        return self.args['entity_id']
    @property
    def next_button_id(self):
        return self.args.get("next_button_id",None)
    @property
    def next_button_topic(self):
        return f"hasp/{self.device_topic}/state/p{self.page}b{self.next_button_id}"
    @property
    def prev_button_id(self):
        return self.args.get("prev_button_id",None)
    @property
    def prev_button_topic(self):
        return f"hasp/{self.device_topic}/state/p{self.page}b{self.prev_button_id}"
    @property
    def pause_button_id(self):
        return self.args.get("pause_button_id",None)
    @property
    def pause_button_topic(self):
        return f"hasp/{self.device_topic}/state/p{self.page}b{self.pause_button_id}"
    @property
    def pause_button_text_topic(self):
        return f"hasp/{self.device_topic}/command/p{self.page}b{self.pause_button_id}.text"
    @property
    def multiline_id(self):
        return self.args["multiline_id"]

    @property
    def progress_bar_id(self):
        return self.args["progress_bar_id"]
    @property
    def progress_bar_max(self):
        return int(self.args["progress_bar_max"])

    @property
    def maximum_number_of_characters(self):
        return int(self.args.get("maximum_number_of_characters")) if "maximum_number_of_characters" in self.args else None

    def trim_under_max(self,string):
        if self.maximum_number_of_characters is None or len(string) < self.maximum_number_of_characters:
            return string
        return string[:self.maximum_number_of_characters-3]+ "..."
    def redraw(self):
        self.render_multiline_string()
        print ("X",self.multiline_value)
        if self.state == "playing":
            self.pause_button_text = "\uE3E4" #pause
        else:
            self.pause_button_text = "\uE40A" # play
        if self.media_duration != "0" and self.media_position is not None and self.media_duration is not None:
            self.progressbar_value = int(self.progress_bar_max)* self.media_position / float(self.media_duration)
        else:
            self.progressbar_value = 0
        self.call_service("mqtt/publish", topic=f"hasp/{self.device_topic}/command/p{self.page}b{self.multiline_id}.text", payload=self.multiline_value)
        self.call_service("mqtt/publish", topic=f"hasp/{self.device_topic}/command/p{self.page}b{self.progress_bar_id}.val", payload=self.progressbar_value)
        self.call_service("mqtt/publish", topic=self.pause_button_text_topic, payload=self.pause_button_text)


    def mqtt_subscribe(self):
        HassHaspWidget.mqtt_subscribe(self)
        if self.next_button_id:
            topic = f"hasp/{self.device_topic}/state/p{self.page}b{self.next_button_id}"
            self.mqtt.listen_event(self.on_mqtt_event_received, "MQTT_MESSAGE", topic=topic)
        if self.prev_button_id:
            topic = f"hasp/{self.device_topic}/state/p{self.page}b{self.prev_button_id}"
            self.mqtt.listen_event(self.on_mqtt_event_received, "MQTT_MESSAGE", topic=topic)
        if self.pause_button_id:
            topic = f"hasp/{self.device_topic}/state/p{self.page}b{self.pause_button_id}"
            self.mqtt.listen_event(self.on_mqtt_event_received, "MQTT_MESSAGE", topic=topic)


    def on_mqtt_event_received(self, event, data, kwargs):
        #topic,message
        assert event == "MQTT_MESSAGE"
        self.log(f"source zolder MQTT {event} **{data}")
        topic = data.get("topic")
        payload = data.get('payload')
        if payload.startswith("{"):
            payload = json.loads(payload)
        else:
            return

        if payload['event'] == 'up':
            print(f"{topic} == {self.next_button_topic}")
            if topic == self.next_button_topic:
                self.call_service("media_player/media_next_track", entity_id=self.entity_id)
            if topic == self.prev_button_topic:
                self.call_service("media_player/media_previous_track", entity_id=self.entity_id)
            if topic == self.pause_button_topic:
                self.call_service("media_player/media_play_pause", entity_id=self.entity_id)

    def on_hass_state_change(self, entity, attribute, old, new, cb_args):
        print(f"=> {attribute} {new}")
        setattr(self, attribute, new)
        self.redraw()
    def render_multiline_string(self):
        if self.state == "off":
            self.multiline_value = ""
            return
        if self.media_title and self.media_album_name and self.media_artist:
            self.multiline_value = f"{self.trim_under_max(self.media_title)}\n{self.trim_under_max(self.media_artist)}\n{self.trim_under_max(self.media_album_name)}"
            return

        #... media_player.jukebox media_title VRT Radio 2 Relax: SANTANA, THE PRODUCT G & B - Maria Maria
        # url_example = "Stubru | : a -  b"
        regex_normal = re.compile("([^:]*)-([^:]*)")
        regex_stubru = re.compile("([^-]*):([^-]*)-([^-]*)")
        result = ""
        regex_stubru_match = None if self.media_title is None else regex_stubru.match(self.media_title)
        regex_normal_match = None if self.media_title is None else regex_normal.match(self.media_title)
        if regex_stubru_match is not None:
            line = regex_stubru_match.groups()[1].strip()
        elif regex_normal_match is not None:
            line = regex_normal_match.groups()[1].strip()
        else:
            line = "" if self.media_title is None else self.media_title.strip()

        result += f"{self.trim_under_max(line)}\n"
        if self.media_artist != None:
            line = self.media_artist
        elif regex_stubru_match is not None:
            line = regex_stubru_match.groups()[2].strip()
        elif regex_normal_match is not None:
            line = regex_normal_match.groups()[0].strip()

        result += f"{self.trim_under_max(line)}\n"
        willy = re.compile(".*willy.*")
        stubru = re.compile(".*stubru.*")
        if self.media_content_id is not None and willy.match(self.media_content_id):
            line = "Radio Willy"
        elif self.media_title is not None and regex_stubru.match(self.media_title):
            line = regex_stubru_match.groups()[0].strip()
        elif self.media_album_name:
            line = self.media_album_name
        else:
            line = "" if self.media_content_id is None else self.media_content_id
        result += f"{self.trim_under_max(line)}\n"
        self.multiline_value = result

    def initialize(self):
        self.state = "off"
        self.multiline_value = "TODO"
        self.progressbar_value = 0
        self.pause_button_text = "?"
        HassHaspWidget.initialize(self)
        self.mqtt_subscribe()
        self.hass_subscribe()
        self.redraw()

    def hass_subscribe(self):
        for attribute_name in ("media_position","media_duration","media_title","media_album_name","media_artist","media_content_id", "state"):
            setattr(self, attribute_name, self.get_state(self.entity_id,attribute=attribute_name))
            self.listen_state(self.on_hass_state_change, self.entity_id, attribute=attribute_name)
            print(f"... {self.entity_id} {attribute_name} {self.get_state(self.entity_id,attribute=attribute_name)}")


