"""Write the invented sample IFC files used by the README, the tests and ``check``.

IFC instance names are a hash sign plus digits. The templates below spell
them as ``@`` plus digits, and ``render`` swaps in the hash sign on write.

Usage: python3 -B samples/make_samples.py [DIR]   (default: this folder)
"""
import os
import re
import sys
from typing import Dict, List, Optional

HASH = chr(35)

TEMPLATES: Dict[str, str] = {
    "cubic-yard-ifc4.ifc": """ISO-10303-21;
HEADER;
FILE_DESCRIPTION(('view'),'2;1');
FILE_NAME('cubic-yard-ifc4.ifc','2026',('A'),('B'),'p','n','n');
FILE_SCHEMA(('IFC4X3_ADD2'));
ENDSEC;
DATA;
@1=IFCPROJECT('g',$,'House',$,$,$,$,$,@14);
@2=IFCDIMENSIONALEXPONENTS(1,0,0,0,0,0,0);
@3=IFCSIUNIT(*,.LENGTHUNIT.,.MILLI.,.METRE.);
@4=IFCMEASUREWITHUNIT(IFCLENGTHMEASURE(304.8),@3);
@5=IFCCONVERSIONBASEDUNIT(@2,.LENGTHUNIT.,'foot',@4);
@6=IFCDIMENSIONALEXPONENTS(2,0,0,0,0,0,0);
@7=IFCSIUNIT(*,.AREAUNIT.,$,.SQUARE_METRE.);
@8=IFCMEASUREWITHUNIT(IFCAREAMEASURE(0.09290304),@7);
@9=IFCCONVERSIONBASEDUNIT(@6,.AREAUNIT.,'square foot',@8);
@10=IFCDIMENSIONALEXPONENTS(3,0,0,0,0,0,0);
@11=IFCSIUNIT(*,.VOLUMEUNIT.,$,.CUBIC_METRE.);
@12=IFCMEASUREWITHUNIT(IFCVOLUMEMEASURE(0.7636),@11);
@13=IFCCONVERSIONBASEDUNIT(@10,.VOLUMEUNIT.,'cubic yard',@12);
@14=IFCUNITASSIGNMENT((@5,@9,@13));
ENDSEC;
END-ISO-10303-21;
""",
    "cycle.ifc": """ISO-10303-21;
HEADER;
FILE_DESCRIPTION(('view'),'2;1');
FILE_NAME('cycle.ifc','2026',('A'),('B'),'p','n','n');
FILE_SCHEMA(('IFC4X3_ADD2'));
ENDSEC;
DATA;
@1=IFCPROJECT('g',$,'House',$,$,$,$,$,@14);
@2=IFCDIMENSIONALEXPONENTS(1,0,0,0,0,0,0);
@3=IFCSIUNIT(*,.LENGTHUNIT.,.MILLI.,.METRE.);
@4=IFCMEASUREWITHUNIT(IFCLENGTHMEASURE(304.8),@3);
@5=IFCCONVERSIONBASEDUNIT(@2,.LENGTHUNIT.,'foot',@4);
@6=IFCDIMENSIONALEXPONENTS(2,0,0,0,0,0,0);
@7=IFCSIUNIT(*,.AREAUNIT.,$,.SQUARE_METRE.);
@8=IFCMEASUREWITHUNIT(IFCAREAMEASURE(0.09290304),@7);
@9=IFCCONVERSIONBASEDUNIT(@6,.AREAUNIT.,'square foot',@8);
@10=IFCDIMENSIONALEXPONENTS(3,0,0,0,0,0,0);
@11=IFCSIUNIT(*,.VOLUMEUNIT.,$,.CUBIC_METRE.);
@12=IFCMEASUREWITHUNIT(IFCVOLUMEMEASURE(0.028316846592),@11);
@13=IFCCONVERSIONBASEDUNIT(@10,.VOLUMEUNIT.,'cubic foot',@12);
@14=IFCUNITASSIGNMENT((@5,@9,@13));
@15=IFCWALL('a',@16,$,$);
@16=IFCOWNERHISTORY(@15,$);
ENDSEC;
END-ISO-10303-21;
""",
    "dangling-ref.ifc": """ISO-10303-21;
HEADER;
FILE_DESCRIPTION(('view'),'2;1');
FILE_NAME('dangling-ref.ifc','2026',('A'),('B'),'p','n','n');
FILE_SCHEMA(('IFC4X3_ADD2'));
ENDSEC;
DATA;
@1=IFCPROJECT('g',$,'House',$,$,$,$,$,@14);
@2=IFCDIMENSIONALEXPONENTS(1,0,0,0,0,0,0);
@3=IFCSIUNIT(*,.LENGTHUNIT.,.MILLI.,.METRE.);
@4=IFCMEASUREWITHUNIT(IFCLENGTHMEASURE(304.8),@3);
@5=IFCCONVERSIONBASEDUNIT(@2,.LENGTHUNIT.,'foot',@4);
@6=IFCDIMENSIONALEXPONENTS(2,0,0,0,0,0,0);
@7=IFCSIUNIT(*,.AREAUNIT.,$,.SQUARE_METRE.);
@8=IFCMEASUREWITHUNIT(IFCAREAMEASURE(0.09290304),@7);
@9=IFCCONVERSIONBASEDUNIT(@6,.AREAUNIT.,'square foot',@8);
@10=IFCDIMENSIONALEXPONENTS(3,0,0,0,0,0,0);
@11=IFCSIUNIT(*,.VOLUMEUNIT.,$,.CUBIC_METRE.);
@12=IFCMEASUREWITHUNIT(IFCVOLUMEMEASURE(0.028316846592),@11);
@13=IFCCONVERSIONBASEDUNIT(@10,.VOLUMEUNIT.,'cubic foot',@12);
@14=IFCUNITASSIGNMENT((@5,@9,@13));
@15=IFCWALL('0abc',$,'Wall',@99);
ENDSEC;
END-ISO-10303-21;
""",
    "duplicate-name.ifc": """ISO-10303-21;
HEADER;
FILE_DESCRIPTION(('view'),'2;1');
FILE_NAME('duplicate-name.ifc','2026',('A'),('B'),'p','n','n');
FILE_SCHEMA(('IFC4X3_ADD2'));
ENDSEC;
DATA;
@1=IFCPROJECT('g',$,'House',$,$,$,$,$,@14);
@2=IFCDIMENSIONALEXPONENTS(1,0,0,0,0,0,0);
@3=IFCSIUNIT(*,.LENGTHUNIT.,.MILLI.,.METRE.);
@4=IFCMEASUREWITHUNIT(IFCLENGTHMEASURE(304.8),@3);
@5=IFCCONVERSIONBASEDUNIT(@2,.LENGTHUNIT.,'foot',@4);
@6=IFCDIMENSIONALEXPONENTS(2,0,0,0,0,0,0);
@7=IFCSIUNIT(*,.AREAUNIT.,$,.SQUARE_METRE.);
@8=IFCMEASUREWITHUNIT(IFCAREAMEASURE(0.09290304),@7);
@9=IFCCONVERSIONBASEDUNIT(@6,.AREAUNIT.,'square foot',@8);
@10=IFCDIMENSIONALEXPONENTS(3,0,0,0,0,0,0);
@11=IFCSIUNIT(*,.VOLUMEUNIT.,$,.CUBIC_METRE.);
@12=IFCMEASUREWITHUNIT(IFCVOLUMEMEASURE(0.028316846592),@11);
@13=IFCCONVERSIONBASEDUNIT(@10,.VOLUMEUNIT.,'cubic foot',@12);
@14=IFCUNITASSIGNMENT((@5,@9,@13));
@014=IFCWALL('a',$,'Wall',$);
ENDSEC;
END-ISO-10303-21;
""",
    "valid-feet.ifc": """ISO-10303-21;
HEADER;
FILE_DESCRIPTION(('view'),'2;1');
FILE_NAME('valid-feet.ifc','2026',('A'),('B'),'p','n','n');
FILE_SCHEMA(('IFC4X3_ADD2'));
ENDSEC;
DATA;
@1=IFCPROJECT('g',$,'House',$,$,$,$,$,@14);
@2=IFCDIMENSIONALEXPONENTS(1,0,0,0,0,0,0);
@3=IFCSIUNIT(*,.LENGTHUNIT.,.MILLI.,.METRE.);
@4=IFCMEASUREWITHUNIT(IFCLENGTHMEASURE(304.8),@3);
@5=IFCCONVERSIONBASEDUNIT(@2,.LENGTHUNIT.,'foot',@4);
@6=IFCDIMENSIONALEXPONENTS(2,0,0,0,0,0,0);
@7=IFCSIUNIT(*,.AREAUNIT.,$,.SQUARE_METRE.);
@8=IFCMEASUREWITHUNIT(IFCAREAMEASURE(0.09290304),@7);
@9=IFCCONVERSIONBASEDUNIT(@6,.AREAUNIT.,'square foot',@8);
@10=IFCDIMENSIONALEXPONENTS(3,0,0,0,0,0,0);
@11=IFCSIUNIT(*,.VOLUMEUNIT.,$,.CUBIC_METRE.);
@12=IFCMEASUREWITHUNIT(IFCVOLUMEMEASURE(0.028316846592),@11);
@13=IFCCONVERSIONBASEDUNIT(@10,.VOLUMEUNIT.,'cubic foot',@12);
@14=IFCUNITASSIGNMENT((@5,@9,@13));
ENDSEC;
END-ISO-10303-21;
""",
    "valid-metric.ifc": """ISO-10303-21;
HEADER;
FILE_DESCRIPTION(('view'),'2;1');
FILE_NAME('valid-metric.ifc','2026',('A'),('B'),'p','n','n');
FILE_SCHEMA(('IFC4X3_ADD2'));
ENDSEC;
DATA;
@1=IFCPROJECT('g',$,'House',$,$,$,$,$,@5);
@2=IFCSIUNIT(*,.LENGTHUNIT.,.MILLI.,.METRE.);
@3=IFCSIUNIT(*,.AREAUNIT.,$,.SQUARE_METRE.);
@4=IFCSIUNIT(*,.VOLUMEUNIT.,$,.CUBIC_METRE.);
@5=IFCUNITASSIGNMENT((@2,@3,@4));
ENDSEC;
END-ISO-10303-21;
""",
}


def render(template: str) -> str:
    """Turn the @-spelled names of a template into real IFC instance names."""
    return re.sub(r"@(?=[0-9])", HASH, template)


def write_samples(directory: str) -> List[str]:
    """Write every sample into directory and return the written paths, sorted."""
    os.makedirs(directory, exist_ok=True)
    paths = []
    for name in sorted(TEMPLATES):
        path = os.path.join(directory, name)
        with open(path, "w", encoding="utf-8", newline="") as handle:
            handle.write(render(TEMPLATES[name]))
        paths.append(path)
    return paths


def main(argv: Optional[List[str]] = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) > 1:
        sys.stderr.write("usage: make_samples.py [DIR]\n")
        return 2
    directory = args[0] if args else os.path.dirname(os.path.abspath(__file__))
    for path in write_samples(directory):
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
