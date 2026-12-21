# Third-Party Notices

CycloidGear Designer uses the following direct dependencies. They are installed
from PyPI and are not redistributed in this repository's source archive.

| Component | Requirement | Version used for validation | License | Source |
| --- | --- | --- | --- | --- |
| NumPy | `>=1.26,<3` | 2.5.5 | BSD-3-Clause and additional permissive notices | https://github.com/numpy/numpy |
| ezdxf | `>=1.3,<2` | 1.4.5 | MIT | https://github.com/mozman/ezdxf |
| Plotly | `>=5.18,<8` | 7.2.0 | MIT | https://github.com/plotly/plotly.py |
| mapbox-earcut | `>=1.0,<2` | 1.0.3 | ISC | https://github.com/skogler/mapbox_earcut_python |
| Streamlit | `>=1.68,<2` | 1.68.0 | Apache-2.0 | https://github.com/streamlit/streamlit |
| pytest | `>=8,<10` | 9.2.0 | MIT | https://github.com/pytest-dev/pytest |

The corresponding license texts are stored in `licenses/`:

- `licenses/numpy-LICENSE.txt`
- `licenses/ezdxf-LICENSE.txt`
- `licenses/plotly-LICENSE.txt`
- `licenses/mapbox-earcut-LICENSE.md`
- `licenses/streamlit-LICENSE.txt`
- `licenses/pytest-LICENSE.txt`

Transitive dependencies are resolved by pip and remain subject to their own
licenses. Review the installed environment before redistributing a bundled or
offline build.
