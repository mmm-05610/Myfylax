import json

from fylax import main


WORK_CASES = [
    ("采购订单_001.pdf", "Work/采购订单"),
    ("采购单_供应商A.xlsx", "Work/采购订单"),
    ("年度合同_2026.docx", "Work/合同"),
    ("customer_contract_v2.pdf", "Work/合同"),
    ("service_agreement_final.docx", "Work/合同"),
    ("发货资料_批次A.zip", "Work/发货资料"),
    ("发货单_001.pdf", "Work/发货资料"),
    ("送货单_华东仓.pdf", "Work/发货资料"),
    ("清关资料_欧盟.docx", "Work/清关资料"),
    ("报关单_深圳.pdf", "Work/清关资料"),
    ("customs_clearance_note.txt", "Work/清关资料"),
    ("结构图纸_A1.dwg", "Work/图纸"),
    ("product_drawing_revB.pdf", "Work/图纸"),
    ("CAD_layout_v3.dxf", "Work/图纸"),
    ("邮件翻译_客户A.docx", "Work/邮件翻译"),
    ("技术翻译_说明书.docx", "Work/邮件翻译"),
    ("email_translation_pack.txt", "Work/邮件翻译"),
]


def _set_work_documents_profile(sandbox):
    cfg = sandbox["config"]
    data = json.loads(cfg.read_text(encoding="utf-8"))

    data["profiles"]["work_documents"] = {
        "rules": {},
        "advanced_rules": [
            {"type": "filename_pattern", "pattern": "*采购订单*", "destination": "Work/采购订单", "use_regex": False, "description": "采购订单相关文件"},
            {"type": "filename_pattern", "pattern": "*采购单*", "destination": "Work/采购订单", "use_regex": False, "description": "采购单相关文件"},
            {"type": "filename_pattern", "pattern": "*合同*", "destination": "Work/合同", "use_regex": False, "description": "合同相关文件"},
            {"type": "filename_pattern", "pattern": "*contract*", "destination": "Work/合同", "use_regex": False, "description": "英文合同文件"},
            {"type": "filename_pattern", "pattern": "*agreement*", "destination": "Work/合同", "use_regex": False, "description": "协议文件"},
            {"type": "filename_pattern", "pattern": "*发货资料*", "destination": "Work/发货资料", "use_regex": False, "description": "发货资料相关"},
            {"type": "filename_pattern", "pattern": "*发货单*", "destination": "Work/发货资料", "use_regex": False, "description": "发货单相关"},
            {"type": "filename_pattern", "pattern": "*送货单*", "destination": "Work/发货资料", "use_regex": False, "description": "送货单相关"},
            {"type": "filename_pattern", "pattern": "*清关资料*", "destination": "Work/清关资料", "use_regex": False, "description": "清关资料相关"},
            {"type": "filename_pattern", "pattern": "*报关*", "destination": "Work/清关资料", "use_regex": False, "description": "报关文件"},
            {"type": "filename_pattern", "pattern": "*customs*", "destination": "Work/清关资料", "use_regex": False, "description": "英文清关文件"},
            {"type": "filename_pattern", "pattern": "*图纸*", "destination": "Work/图纸", "use_regex": False, "description": "图纸文件"},
            {"type": "filename_pattern", "pattern": "*drawing*", "destination": "Work/图纸", "use_regex": False, "description": "英文图纸文件"},
            {"type": "filename_pattern", "pattern": "*CAD*", "destination": "Work/图纸", "use_regex": False, "description": "CAD图纸文件"},
            {"type": "filename_pattern", "pattern": "*邮件翻译*", "destination": "Work/邮件翻译", "use_regex": False, "description": "邮件翻译文件"},
            {"type": "filename_pattern", "pattern": "*翻译*", "destination": "Work/邮件翻译", "use_regex": False, "description": "翻译文件"},
            {"type": "filename_pattern", "pattern": "*translation*", "destination": "Work/邮件翻译", "use_regex": False, "description": "英文翻译文件"},
        ],
    }
    data["active_profile"] = "work_documents"

    cfg.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def test_work_documents_17_rules_full_regression(sandbox):
    src = sandbox["source"]
    dst = sandbox["target"]

    _set_work_documents_profile(sandbox)

    for name, _dest in WORK_CASES:
        (src / name).write_text("x", encoding="utf-8")

    result = main.organize_folder(
        str(src),
        include_subfolders=False,
        mode="move",
        dry_run=False,
        skip_hidden=True,
        target_root=str(dst),
        allow_dangerous=True,
    )

    assert len(result["errors"]) == 0

    for name, rel_dest in WORK_CASES:
        assert (dst / rel_dest / name).exists(), f"Not found in expected destination: {rel_dest}/{name}"
