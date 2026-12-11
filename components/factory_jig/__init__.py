import esphome.codegen as cg
from esphome.components import wifi
import esphome.config_validation as cv
from esphome.const import CONF_ID

DEPENDENCIES = ["wifi"]

factory_jig_ns = cg.esphome_ns.namespace("factory_jig")
FactoryJig = factory_jig_ns.class_("FactoryJig", cg.Component)

CONFIG_SCHEMA = cv.Schema(
    {cv.GenerateID(): cv.declare_id(FactoryJig)}
).extend(cv.COMPONENT_SCHEMA)


async def to_code(config):
    wifi.request_wifi_scan_results_listener()
    wifi.request_wifi_scan_results()
    var = cg.new_Pvariable(config[CONF_ID])
    await cg.register_component(var, config)
