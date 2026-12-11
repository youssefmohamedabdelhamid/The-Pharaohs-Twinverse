"""Imports every module's ORM models so that metadata.create_all sees all tables."""
from .modules.artifacts import models as _artifacts  # noqa: F401
from .modules.audit import models as _audit  # noqa: F401
from .modules.auth import models as _auth  # noqa: F401
from .modules.jobs import models as _jobs  # noqa: F401
from .modules.measurement import models as _measurement  # noqa: F401
from .modules.publication import models as _publication  # noqa: F401
from .modules.reports import models as _reports  # noqa: F401
from .modules.restoration import models as _restoration  # noqa: F401
from .modules.review import models as _review  # noqa: F401
from .modules.twin import models as _twin  # noqa: F401
