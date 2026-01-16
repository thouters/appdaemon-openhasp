import appdaemon.plugins.hass.hassapi as hass
from decimal import Decimal
from datetime import timedelta, datetime
import mqttapi as mqtt

default_colors = (
    (0, 2, '#6f706f'),
    (2, 10, '#0c7600'),
    (10, 50, '#537600'),
    (50, 200, '#767200'),
    (200, 500, '#765500'),
    (500, 1000, '#763500'),
    (1000, 3000, '#761400'),
    (3000, 10000, '#760000'),
)

openhasp_config = """
{"obj":"bar","id":42,"x":5,"y":290,"w":300,"h":30,   "border_width":0,"val":70,"bg_color10":"#a83232", "bg_color":"#111111","radius10":5,"radius00":5}
{"obj":"label","id":43,"x":5,"y":290,"w":300,"h":30,"bg_color":"#000000","border_color":"#C7BAA7","border_width":0,"text":"Warmtepomp hitte","text_font":26,"align":"left"}
{"obj":"label","id":44,"x":150,"y":290,"w":150,"h":30,"bg_color":"#000000","border_color":"#C7BAA7","border_width":0,"text":"10W","text_font":26,"align":"right"}

{"obj":"bar","id":45,"x":5,"y":325,"w":300,"h":30,   "border_width":0,"val":50,"bg_color10":"#3ea832", "bg_color":"#111111","radius10":5,"radius00":5}
{"obj":"label","id":46,"x":5,"y":325,"w":300,"h":30,"bg_color":"#111111","border_color":"#C7BAA7","border_width":0,"text":"Thuinhuis","text_font":26,"align":"left"}
{"obj":"label","id":47,"x":5,"y":325,"w":300,"h":30,"bg_color":"#000000","border_color":"#C7BAA7","border_width":0,"text":"20W","text_font":26,"align":"right"}

{"obj":"bar","id":48,"x":5,"y":360,"w":300,"h":30,   "border_width":0,"val":20,"bg_color10":"#a8a432", "bg_color":"#111111","radius10":5,"radius00":5}
{"obj":"label","id":49,"x":5,"y":360,"w":300,"h":30,"bg_color":"#111111","border_color":"#C7BAA7","border_width":0,"text":"Keuken","text_font":26,"align":"left"}
{"obj":"label","id":50,"x":5,"y":360,"w":300,"h":30,"bg_color":"#000000","border_color":"#C7BAA7","border_width":0,"text":"30W","text_font":26,"align":"right"}

"""

class PowerConsumers(hass.Hass, mqtt.Mqtt):
    @property
    def force_bar_color(self):
        return self.args.get('force_bar_color',{})
    @property
    def widget_start_id(self):
        return self.args['widget_start_id']
    @property
    def widgets(self):
        return int(self.args['widgets'])

    @property
    def device_topic(self):
        return self.args['device_topic']
    @property
    def sensors(self):
        return self.args["sensors"]
    @property
    def lwt_topic(self):
        return self.args["lwt_topic"]
    @property
    def page(self):
        return self.args['page']
    @property
    def colors(self):
        return self.args.get('colors',default_colors)

    def validate_args(self):
        assert isinstance(self.colors, list) or isinstance(self.colors, tuple), f"colors must be a list or tuple"
        for value in self.colors:
            assert isinstance(value, list) or isinstance(value, tuple), f"list entry {value} should be a list or tuple"
            assert isinstance(value[0], int), f"list entry {value[0]} should be a number"
            assert isinstance(value[1], int), f"list entry {value[1]} should be a number"
            assert isinstance(value[2], str), f"list entry {value[2]} should be a string"
            assert value[2].startswith("#"), f"list entry {value[2]} should be a HTML color"
            assert len(value[2])==7, f"list entry {value[2]} should be a HTML color"

    def update(self, entity, attribute, old, new, cb_args):
        self.log(f"got update for  {entity}: {new}")
        new = int(float(new))
        self.db[entity] = new
        self.redraw()

    def redraw(self):
        print("redrawing!")
        if len(self.db) == 0:
            return
        highest = max((float(v) for v in self.db.values()))
        to_show = list(reversed(sorted(self.db.items(), key=lambda x:x[1])))
        to_show = list(to_show)[0:self.widgets]
        for i, (e, v) in enumerate(to_show):
            try:
                self.publish_entry(i, self.sensors[e], float(v)*100/highest, v)
            except ZeroDivisionError:
                pass
    def re_evaluate(self):
        self.publish_entry(0, "test", 40, 20)

    def watt_to_color(self, watt):
        for start, end, color in self.colors:
            if watt > end:
                continue
            if watt < end:
                return color
        return self.colors[0][2]
    def publish_entry(self, index, name, percent, value):
        topic = f"hasp/{self.device_topic}/command/p{self.page}b{self.widget_start_id+3*index+0}.val"
        self.call_service("mqtt/publish", topic=topic, payload=f"{percent}")
        if name in self.force_bar_color.keys():
            color = self.force_bar_color[name]
        else:
            color = self.watt_to_color(value)
        self.call_service("mqtt/publish", topic=f"hasp/{self.device_topic}/command/p{self.page}b{self.widget_start_id+3*index+0}.bg_color10", payload=color)
        self.call_service("mqtt/publish", topic=f"hasp/{self.device_topic}/command/p{self.page}b{self.widget_start_id+3*index+1}.text", payload=name)
        self.call_service("mqtt/publish", topic=f"hasp/{self.device_topic}/command/p{self.page}b{self.widget_start_id+3*index+2}.text", payload=f"{value}W")

    def initialize(self):
        self.db = {}
        self.mqtt = self.get_plugin_api("MQTT")
        self.validate_args()

        for entity_name in self.sensors.keys():
            try:
                self.db[entity_name] = int(float(self.get_state(entity_name)))
            except Exception as e:
                self.log(f"can't retrieve entity {entity_name} on start")
            self.listen_state(self.update, entity_name)

        self.mqtt.listen_event(self.mqtt_message_received_event, "MQTT_MESSAGE", topic=self.lwt_topic)

    def mqtt_message_received_event(self, event, data, kwargs):
        #topic,message
        assert event == "MQTT_MESSAGE"
        self.log(f"MQTT {event} **{data}")
        topic = data.get("topic")
        payload = data.get('payload')
        if payload.startswith("{"):
            payload = json.loads(payload)
        self.redraw()

