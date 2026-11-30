"""Keep native work within the business day currently open in the paired run."""

import ast

from study import require


def publish(path, source):
    compile(source, str(path), "exec")
    candidate = path.with_suffix(".clock-tmp")
    with candidate.open("x", encoding="utf-8") as stream:
        stream.write(source)
    candidate.replace(path)


def repair_staged(src):
    clock = src / "sim_clock.py"
    source = clock.read_text(encoding="utf-8")
    tree = ast.parse(source)
    function = next(node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)
                    and node.name == "_enforce_business_hours")
    nodes = source.splitlines(keepends=True)
    before = nodes[function.lineno - 1:function.end_lineno]
    require(any("next_day = dt + timedelta(days=1)" in line for line in before)
            and any("return next_day.replace(" in line for line in before),
            "Native overnight-rollover source guard differs")
    updated = nodes[:function.lineno - 1] + [
        "    def _enforce_business_hours(self, dt: datetime) -> datetime:\n",
        "        last = self._get_default_start().replace(hour=DAY_END_HOUR, minute=DAY_END_MINUTE)\n",
        "        return min(dt, last)\n",
    ] + nodes[function.end_lineno:]
    publish(clock, "".join(updated))

    normal = src / "normal_day.py"
    source = normal.read_text(encoding="utf-8")
    anchor = "                for idx, item in enumerate(eng_plan.agenda):\n"
    require(source.count(anchor) == 1 and "_paired_site=" in source,
            "Native agenda capacity guard requires exact staged source")
    capacity = (
        "                    actor = eng_plan.name\n"
        "                    peers = [name for name in (item.collaborator or ()) if name in self._all_names]\n"
        "                    last = self._clock._enforce_business_hours(datetime.fromisoformat(date_str + 'T23:59:59'))\n"
        "                    actual = max(self._clock.now(name) for name in [actor, *peers])\n"
        "                    if not item.deferred and (actual >= last or actual + timedelta(hours=item.estimated_hrs) > last):\n"
        "                        item.deferred = True\n"
        "                        item.defer_reason = 'No remaining capacity before business close.'\n"
    )
    publish(normal, source.replace(anchor, anchor + capacity, 1))
