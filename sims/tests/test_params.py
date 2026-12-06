# -*- coding: utf-8 -*-
"""参数与 JSON 校验测试（D5 参数契约、plant_model.md §4.2 schema）。

被测对象：sims/plant/params.py 的 PlantParams（__post_init__ 量程校验 +
from_dict 未知键校验）与 load_plant_params（顶层版本字段校验）。
断言口径：params.json 与代码默认值逐字段相等（round-trip 锁定不漂移）、
错误路径异常类型与消息关键词、量程校验代表性分支。
"""

import json

import pytest

from sims.plant.params import PlantParams, load_plant_params

PARAMS_JSON = "sims/params/params.json"


class TestRoundTripLock:
    """参数文件与代码默认值不漂移（2.5 逐字段核对结论的回归锁定）。"""

    def test_params_json_matches_defaults(self):
        """load_plant_params(params.json) 逐字段等于 PlantParams() 默认构造。"""
        loaded = load_plant_params(PARAMS_JSON)
        defaults = PlantParams()
        for f in type(defaults).__dataclass_fields__.values():
            assert getattr(loaded, f.name) == getattr(defaults, f.name), \
                f"字段 {f.name} 漂移：JSON={getattr(loaded, f.name)} vs 默认={getattr(defaults, f.name)}"


def _write_params(tmp_path, payload: dict) -> str:
    """写临时参数文件，返回路径字符串。"""
    path = tmp_path / "params_tmp.json"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return str(path)


class TestLoadPlantParamsErrors:
    """load_plant_params 错误路径（D5 版本字段校验）。"""

    def test_missing_schema_version(self, tmp_path):
        """缺 schema_version → KeyError（消息含 D5）。"""
        p = _write_params(tmp_path, {"param_version": "1.0-x", "plant": {}})
        with pytest.raises(KeyError, match="D5"):
            load_plant_params(p)

    def test_missing_param_version(self, tmp_path):
        """缺 param_version → KeyError（消息含 D5）。"""
        p = _write_params(tmp_path, {"schema_version": "1.0", "plant": {}})
        with pytest.raises(KeyError, match="D5"):
            load_plant_params(p)

    def test_unsupported_schema_version(self, tmp_path):
        """schema_version 不匹配 → ValueError。"""
        p = _write_params(tmp_path, {"schema_version": "9.9", "param_version": "x", "plant": {}})
        with pytest.raises(ValueError, match="schema_version"):
            load_plant_params(p)

    def test_plant_group_not_dict(self, tmp_path):
        """plant 组非 dict → TypeError。"""
        p = _write_params(tmp_path, {"schema_version": "1.0", "param_version": "x", "plant": [1, 2]})
        with pytest.raises(TypeError):
            load_plant_params(p)

    def test_unknown_key_raises(self, tmp_path):
        """plant 组未知键 → KeyError（防 schema 笔误静默丢失）。"""
        p = _write_params(tmp_path, {
            "schema_version": "1.0", "param_version": "x",
            "plant": {"no_such_field": 1.0},
        })
        with pytest.raises(KeyError, match="未知 plant 参数字段"):
            load_plant_params(p)

    def test_minimal_valid_payload(self, tmp_path):
        """最小合法 payload（空 plant 组）→ 全默认 PlantParams。"""
        p = _write_params(tmp_path, {"schema_version": "1.0", "param_version": "x", "plant": {}})
        loaded = load_plant_params(p)
        assert loaded == PlantParams()


class TestPlantParamsRangeChecks:
    """量程校验代表性分支（16 条 checks 中的越界样本）。"""

    @pytest.mark.parametrize(
        "field, bad_value",
        [
            ("u_dz", 0.6),          # > 0.5 上限
            ("u_dz", -0.1),         # < 0 下限
            ("enc_j_bits", 17),     # 8–16 之外
            ("enc_j_bits", 7),
            ("delay_steps", 3),     # {1, 2} 之外
            ("delay_steps", 0),
            ("L_a", -1.0),          # 必须为正
            ("R_a", 0.0),
            ("J_m", -1.0e-5),
            ("J_j", 0.0),
            ("k_t", -1.0),
            ("pulley_r", 0.0),
            ("gear_ratio", 0.0),
            ("enc_m_counts", 0.0),
            ("v_strib", 0.0),
            ("k_s", -0.1),          # 不得为负
            ("mu_sh", -0.1),
            ("tau_st_sh", -0.1),
            ("k_env", -1.0),        # k_env/c_env 不得为负
            ("c_env", -0.01),
        ],
    )
    def test_invalid_value_raises_value_error(self, field, bad_value):
        """越界值构造 → ValueError（消息含「PlantParams 校验失败」）。"""
        with pytest.raises(ValueError, match="PlantParams 校验失败"):
            PlantParams(**{field: bad_value})

    def test_boundary_values_valid(self):
        """量程边界值合法：u_dz=0/0.5、enc_j_bits=8/16、delay_steps=1/2、k_s=0。"""
        PlantParams(u_dz=0.0)
        PlantParams(u_dz=0.5)
        PlantParams(enc_j_bits=8)
        PlantParams(enc_j_bits=16)
        PlantParams(delay_steps=1)
        PlantParams(delay_steps=2)
        PlantParams(k_s=0.0)
        PlantParams(k_env=0.0, c_env=0.0)

    def test_from_dict_unknown_key(self):
        """from_dict 未知键 → KeyError（消息含「未知 plant 参数字段」）。"""
        with pytest.raises(KeyError, match="未知 plant 参数字段"):
            PlantParams.from_dict({"no_such_field": 1.0})

    def test_from_dict_valid_subset(self):
        """from_dict 部分字段合法构造：其余字段取默认值。"""
        p = PlantParams.from_dict({"bus_voltage": 11.0, "delay_steps": 2})
        assert p.bus_voltage == 11.0
        assert p.delay_steps == 2
        assert p == PlantParams(bus_voltage=11.0, delay_steps=2)
