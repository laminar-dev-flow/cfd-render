# SPDX-License-Identifier: GPL-3.0-or-later
"""CFD Render: import CFD results (VTK/VTU) into Blender and color them by field.

Entry point of the extension. Blender calls register() when the extension is
enabled and unregister() when it is disabled. Each submodule owns its classes
and exposes its own register/unregister, which keeps this file short.
"""

from . import legend, operators, panels, properties

# Order matters: properties and operators first (the panel uses them), and
# reverse order on unregister.
_modules = (properties, legend, operators, panels)


def register():
    for module in _modules:
        module.register()


def unregister():
    for module in reversed(_modules):
        module.unregister()
