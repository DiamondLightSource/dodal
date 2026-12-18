from ophyd_async.core import YamlSettingsProvider
from ophyd_async.fastcs.panda import HDFPanda, apply_panda_settings
from ophyd_async.plan_stubs import retrieve_snapshot


def load_panda_from_yaml(yaml_directory: str, yaml_file_name: str, panda: HDFPanda):
    provider = YamlSettingsProvider(yaml_directory)
    snapshot = yield from retrieve_snapshot(provider, yaml_file_name, panda)
    yield from apply_panda_settings(snapshot.settings)
