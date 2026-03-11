from engine.components.transform import Transform
from engine.components.sprite_renderer import SpriteRenderer
from engine.components.collider import BoxCollider, CircleCollider, Rigidbody
from engine.components.script_component import ScriptComponent, UserScript
from engine.components.camera import Camera

COMPONENT_REGISTRY = {
    "Transform": Transform,
    "SpriteRenderer": SpriteRenderer,
    "BoxCollider": BoxCollider,
    "CircleCollider": CircleCollider,
    "Rigidbody": Rigidbody,
    "ScriptComponent": ScriptComponent,
    "Camera": Camera,
}

def component_from_dict(data):
    ctype = data.get("type")
    cls = COMPONENT_REGISTRY.get(ctype)
    if cls and hasattr(cls, "from_dict"):
        return cls.from_dict(data)
    return None
