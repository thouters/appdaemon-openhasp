import appdaemon.plugins.hass.hassapi as hass
from decimal import Decimal
import random
from datetime import timedelta, datetime
from hasshaspwidget import HassHaspWidget
from dataclasses import dataclass
from typing import List, Optional
from math import sin, cos, pi



class CircleArrange(HassHaspWidget):
    """
    This implements multicolor arcs each composed of dials.
    Suggested use:
    The first is from left to right, and will show grid use and solar
    The first is from right to left, and will show grid injection and battery charge power
    of these pairs, the one with the smallest value will be in the foreground
    """

    @property
    def screen_diameter(self):
        return int(self.args['screen_diameter'])

    @property
    def widget_diameter(self):
        return int(self.args['widget_diameter'])

    @property
    def text_font_size(self):
        return int(self.args['text_font_size'])
    @property
    def edge_clearance(self):
        return int(self.args['edge_clearance'])
    @property
    def widget_ids(self):
        return map(int,self.args['widgets'])
    @property
    def offsets(self):
        return list(map(int,self.args.get('offsets',[0,0])))


    def widget_x_topic(self, id_):
        return f"hasp/{self.device_topic}/command/p{self.page}b{id_}.x"
    def widget_y_topic(self, id_):
        return f"hasp/{self.device_topic}/command/p{self.page}b{id_}.y"
    def widget_w_topic(self, id_):
        return f"hasp/{self.device_topic}/command/p{self.page}b{id_}.w"
    def widget_h_topic(self, id_):
        return f"hasp/{self.device_topic}/command/p{self.page}b{id_}.h"

    def widget_textfont_topic(self, id_):
        return f"hasp/{self.device_topic}/command/p{self.page}b{id_}.text_font"

    def recalculate(self):
        self.widget_positions = []
        angle_increment =  2*pi / len(list(self.widget_ids))
        screen_radius = self.screen_diameter/2
        widget_radius = self.widget_diameter/2
        r = screen_radius - widget_radius - self.edge_clearance
        for i, widget_id in enumerate(self.widget_ids):
            angle = i*angle_increment
            print(f"sin({angle}) = {sin(angle)}")
            x = cos(angle)*r
            y = sin(angle)*r
            self.widget_positions += [(
                widget_id,
                screen_radius + x - widget_radius + self.offsets[0],
                screen_radius + y - widget_radius + self.offsets[1],
            )]

    def redraw(self):
        for widget_id, x, y in self.widget_positions:
            self.mqtt_publish(self.widget_x_topic(widget_id), x)
            self.mqtt_publish(self.widget_y_topic(widget_id), y)
            self.mqtt_publish(self.widget_w_topic(widget_id), self.widget_diameter)
            self.mqtt_publish(self.widget_h_topic(widget_id), self.widget_diameter)
            self.mqtt_publish(self.widget_textfont_topic(widget_id), self.text_font_size)

    def mqtt_publish(self, topic, payload):
        print(f"> {topic} = {payload}")
        self.call_service("mqtt/publish", topic=topic, payload=payload)

    def initialize(self):
        HassHaspWidget.initialize(self)
        self.mqtt_subscribe()
        self.recalculate()
        self.redraw()


