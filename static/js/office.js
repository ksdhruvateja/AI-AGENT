const Office=(()=>{
const layout={
  "agents": [
    {
      "id": "01",
      "zone": "lead",
      "zoneName": "Lead Discovery",
      "x": 531.8,
      "y": 264.4,
      "shirt": "#7aa07a",
      "chair": "#a9c7a2",
      "skin": "#d9a07a",
      "hair": "#a5683a",
      "mug": "#e0784f",
      "shirtDark": "#678867",
      "chairDark": "#8aa384",
      "chairMid": "#98b391"
    },
    {
      "id": "03",
      "zone": "lead",
      "zoneName": "Lead Discovery",
      "x": 467.0,
      "y": 301.8,
      "shirt": "#7aa07a",
      "chair": "#a9c7a2",
      "skin": "#7a4f36",
      "hair": "#1f1b1a",
      "mug": "#7aa07a",
      "shirtDark": "#678867",
      "chairDark": "#8aa384",
      "chairMid": "#98b391"
    },
    {
      "id": "02",
      "zone": "lead",
      "zoneName": "Lead Discovery",
      "x": 614.2,
      "y": 312.0,
      "shirt": "#7aa07a",
      "chair": "#a9c7a2",
      "skin": "#a8714f",
      "hair": "#55413a",
      "mug": "#7d6cc4",
      "shirtDark": "#678867",
      "chairDark": "#8aa384",
      "chairMid": "#98b391"
    },
    {
      "id": "04",
      "zone": "lead",
      "zoneName": "Lead Discovery",
      "x": 549.4,
      "y": 349.4,
      "shirt": "#7aa07a",
      "chair": "#a9c7a2",
      "skin": "#f4d2b8",
      "hair": "#c79a5b",
      "mug": "#ffffff",
      "shirtDark": "#678867",
      "chairDark": "#8aa384",
      "chairMid": "#98b391"
    },
    {
      "id": "05",
      "zone": "outreach",
      "zoneName": "Outreach",
      "x": 366.9,
      "y": 359.6,
      "shirt": "#8a7fc6",
      "chair": "#bdb4e6",
      "skin": "#c88b62",
      "hair": "#6b4a32",
      "mug": "#e0784f",
      "shirtDark": "#756ba8",
      "chairDark": "#9a93bc",
      "chairMid": "#aaa2cf"
    },
    {
      "id": "07",
      "zone": "outreach",
      "zoneName": "Outreach",
      "x": 302.1,
      "y": 397.0,
      "shirt": "#8a7fc6",
      "chair": "#bdb4e6",
      "skin": "#d9a07a",
      "hair": "#3b2a22",
      "mug": "#7aa07a",
      "shirtDark": "#756ba8",
      "chairDark": "#9a93bc",
      "chairMid": "#aaa2cf"
    },
    {
      "id": "06",
      "zone": "outreach",
      "zoneName": "Outreach",
      "x": 449.3,
      "y": 407.2,
      "shirt": "#8a7fc6",
      "chair": "#bdb4e6",
      "skin": "#f1c7a5",
      "hair": "#2d2420",
      "mug": "#7d6cc4",
      "shirtDark": "#756ba8",
      "chairDark": "#9a93bc",
      "chairMid": "#aaa2cf"
    },
    {
      "id": "08",
      "zone": "outreach",
      "zoneName": "Outreach",
      "x": 384.6,
      "y": 444.6,
      "shirt": "#8a7fc6",
      "chair": "#bdb4e6",
      "skin": "#a8714f",
      "hair": "#a5683a",
      "mug": "#ffffff",
      "shirtDark": "#756ba8",
      "chairDark": "#9a93bc",
      "chairMid": "#aaa2cf"
    },
    {
      "id": "20",
      "zone": "marketing",
      "zoneName": "Marketing Studio",
      "x": 196.1,
      "y": 444.6,
      "shirt": "#de7d8f",
      "chair": "#ef9fb0",
      "skin": "#a8714f",
      "hair": "#2d2420",
      "mug": "#ffffff",
      "shirtDark": "#bc6a79",
      "chairDark": "#c38290",
      "chairMid": "#d78f9e"
    },
    {
      "id": "21",
      "zone": "marketing",
      "zoneName": "Marketing Studio",
      "x": 255.0,
      "y": 478.6,
      "shirt": "#de7d8f",
      "chair": "#ef9fb0",
      "skin": "#7a4f36",
      "hair": "#3b2a22",
      "mug": "#e0784f",
      "shirtDark": "#bc6a79",
      "chairDark": "#c38290",
      "chairMid": "#d78f9e"
    },
    {
      "id": "25",
      "zone": "marketing",
      "zoneName": "Marketing Studio",
      "x": 134.3,
      "y": 480.3,
      "shirt": "#de7d8f",
      "chair": "#ef9fb0",
      "skin": "#d9a07a",
      "hair": "#c79a5b",
      "mug": "#e0784f",
      "shirtDark": "#bc6a79",
      "chairDark": "#c38290",
      "chairMid": "#d78f9e"
    },
    {
      "id": "19",
      "zone": "lounge",
      "zoneName": "Command Lounge",
      "x": 640.7,
      "y": 493.9,
      "shirt": "#e0784f",
      "chair": "#f0a283",
      "skin": "#d9a07a",
      "hair": "#6b4a32",
      "mug": "#7aa07a",
      "shirtDark": "#be6643",
      "chairDark": "#c4846b",
      "chairMid": "#d89175"
    },
    {
      "id": "22",
      "zone": "marketing",
      "zoneName": "Marketing Studio",
      "x": 313.9,
      "y": 512.6,
      "shirt": "#de7d8f",
      "chair": "#ef9fb0",
      "skin": "#f4d2b8",
      "hair": "#a5683a",
      "mug": "#7d6cc4",
      "shirtDark": "#bc6a79",
      "chairDark": "#c38290",
      "chairMid": "#d78f9e"
    },
    {
      "id": "26",
      "zone": "marketing",
      "zoneName": "Marketing Studio",
      "x": 193.2,
      "y": 514.3,
      "shirt": "#de7d8f",
      "chair": "#ef9fb0",
      "skin": "#a8714f",
      "hair": "#6b4a32",
      "mug": "#7d6cc4",
      "shirtDark": "#bc6a79",
      "chairDark": "#c38290",
      "chairMid": "#d78f9e"
    },
    {
      "id": "12",
      "zone": "analytics",
      "zoneName": "Analytics",
      "x": 982.3,
      "y": 541.5,
      "shirt": "#5f8fb0",
      "chair": "#a9c6d9",
      "skin": "#f1c7a5",
      "hair": "#6b4a32",
      "mug": "#ffffff",
      "shirtDark": "#507995",
      "chairDark": "#8aa2b1",
      "chairMid": "#98b2c3"
    },
    {
      "id": "23",
      "zone": "marketing",
      "zoneName": "Marketing Studio",
      "x": 372.8,
      "y": 546.6,
      "shirt": "#de7d8f",
      "chair": "#ef9fb0",
      "skin": "#c88b62",
      "hair": "#55413a",
      "mug": "#7aa07a",
      "shirtDark": "#bc6a79",
      "chairDark": "#c38290",
      "chairMid": "#d78f9e"
    },
    {
      "id": "27",
      "zone": "marketing",
      "zoneName": "Marketing Studio",
      "x": 252.1,
      "y": 548.3,
      "shirt": "#de7d8f",
      "chair": "#ef9fb0",
      "skin": "#7a4f36",
      "hair": "#2d2420",
      "mug": "#7aa07a",
      "shirtDark": "#bc6a79",
      "chairDark": "#c38290",
      "chairMid": "#d78f9e"
    },
    {
      "id": "24",
      "zone": "marketing",
      "zoneName": "Marketing Studio",
      "x": 431.7,
      "y": 580.6,
      "shirt": "#de7d8f",
      "chair": "#ef9fb0",
      "skin": "#f1c7a5",
      "hair": "#1f1b1a",
      "mug": "#ffffff",
      "shirtDark": "#bc6a79",
      "chairDark": "#c38290",
      "chairMid": "#d78f9e"
    },
    {
      "id": "28",
      "zone": "marketing",
      "zoneName": "Marketing Studio",
      "x": 310.9,
      "y": 582.3,
      "shirt": "#de7d8f",
      "chair": "#ef9fb0",
      "skin": "#f4d2b8",
      "hair": "#3b2a22",
      "mug": "#ffffff",
      "shirtDark": "#bc6a79",
      "chairDark": "#c38290",
      "chairMid": "#d78f9e"
    },
    {
      "id": "09",
      "zone": "proposals",
      "zoneName": "Proposals and Inbox",
      "x": 826.2,
      "y": 590.8,
      "shirt": "#d8a24a",
      "chair": "#efc98a",
      "skin": "#7a4f36",
      "hair": "#55413a",
      "mug": "#e0784f",
      "shirtDark": "#b7893e",
      "chairDark": "#c3a471",
      "chairMid": "#d7b47c"
    },
    {
      "id": "11",
      "zone": "proposals",
      "zoneName": "Proposals and Inbox",
      "x": 755.6,
      "y": 631.6,
      "shirt": "#d8a24a",
      "chair": "#efc98a",
      "skin": "#c88b62",
      "hair": "#c79a5b",
      "mug": "#7aa07a",
      "shirtDark": "#b7893e",
      "chairDark": "#c3a471",
      "chairMid": "#d7b47c"
    },
    {
      "id": "10",
      "zone": "proposals",
      "zoneName": "Proposals and Inbox",
      "x": 908.7,
      "y": 638.4,
      "shirt": "#d8a24a",
      "chair": "#efc98a",
      "skin": "#f4d2b8",
      "hair": "#1f1b1a",
      "mug": "#7d6cc4",
      "shirtDark": "#b7893e",
      "chairDark": "#c3a471",
      "chairMid": "#d7b47c"
    },
    {
      "id": "13",
      "zone": "partners",
      "zoneName": "Partnerships and Procurement",
      "x": 531.8,
      "y": 638.4,
      "shirt": "#9a86c9",
      "chair": "#c4b8e6",
      "skin": "#d9a07a",
      "hair": "#2d2420",
      "mug": "#e0784f",
      "shirtDark": "#8271aa",
      "chairDark": "#a096bc",
      "chairMid": "#b0a5cf"
    },
    {
      "id": "18",
      "zone": "proposals",
      "zoneName": "Proposals and Inbox",
      "x": 838.0,
      "y": 679.2,
      "shirt": "#d8a24a",
      "chair": "#efc98a",
      "skin": "#f1c7a5",
      "hair": "#c79a5b",
      "mug": "#7d6cc4",
      "shirtDark": "#b7893e",
      "chairDark": "#c3a471",
      "chairMid": "#d7b47c"
    },
    {
      "id": "14",
      "zone": "partners",
      "zoneName": "Partnerships and Procurement",
      "x": 608.3,
      "y": 682.6,
      "shirt": "#9a86c9",
      "chair": "#c4b8e6",
      "skin": "#a8714f",
      "hair": "#3b2a22",
      "mug": "#7d6cc4",
      "shirtDark": "#8271aa",
      "chairDark": "#a096bc",
      "chairMid": "#b0a5cf"
    },
    {
      "id": "16",
      "zone": "partners",
      "zoneName": "Partnerships and Procurement",
      "x": 508.2,
      "y": 696.2,
      "shirt": "#9a86c9",
      "chair": "#c4b8e6",
      "skin": "#f4d2b8",
      "hair": "#55413a",
      "mug": "#ffffff",
      "shirtDark": "#8271aa",
      "chairDark": "#a096bc",
      "chairMid": "#b0a5cf"
    },
    {
      "id": "15",
      "zone": "partners",
      "zoneName": "Partnerships and Procurement",
      "x": 684.9,
      "y": 726.8,
      "shirt": "#9a86c9",
      "chair": "#c4b8e6",
      "skin": "#7a4f36",
      "hair": "#a5683a",
      "mug": "#7aa07a",
      "shirtDark": "#8271aa",
      "chairDark": "#a096bc",
      "chairMid": "#b0a5cf"
    },
    {
      "id": "17",
      "zone": "partners",
      "zoneName": "Partnerships and Procurement",
      "x": 584.8,
      "y": 740.4,
      "shirt": "#9a86c9",
      "chair": "#c4b8e6",
      "skin": "#c88b62",
      "hair": "#1f1b1a",
      "mug": "#e0784f",
      "shirtDark": "#8271aa",
      "chairDark": "#a096bc",
      "chairMid": "#b0a5cf"
    }
  ],
  "zones": [
    {
      "key": "lead",
      "name": "Lead Discovery",
      "x": 620.1,
      "y": 165.8,
      "w": 164,
      "icon": "M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM21 21l-5-5"
    },
    {
      "key": "outreach",
      "name": "Outreach",
      "x": 291.8,
      "y": 272.1,
      "w": 116,
      "icon": "M22 2 11 13M22 2l-7 20-4-9-9-4z"
    },
    {
      "key": "marketing",
      "name": "Marketing Studio",
      "x": 110.7,
      "y": 374.9,
      "w": 180,
      "icon": "M12 3l2 6 6 2-6 2-2 6-2-6-6-2 6-2z"
    },
    {
      "key": "library",
      "name": "Memory / Knowledge",
      "x": 832.1,
      "y": 247.4,
      "w": 196,
      "icon": "M4 4h6v16H4zM14 4h6v16h-6z"
    },
    {
      "key": "analytics",
      "name": "Analytics",
      "x": 1066.2,
      "y": 326.4,
      "w": 124,
      "icon": "M4 20V10M10 20V4M16 20v-7M22 20H2"
    },
    {
      "key": "proposals",
      "name": "Proposals and Inbox",
      "x": 758.5,
      "y": 490.5,
      "w": 204,
      "icon": "M6 3h8l5 5v13H6zM14 3v5h5"
    },
    {
      "key": "partners",
      "name": "Partners and Bids",
      "x": 752.6,
      "y": 760.8,
      "w": 188,
      "icon": "M3 21h18M5 21V10M19 21V10M12 21V10M2 10l10-6 10 6z"
    },
    {
      "key": "lounge",
      "name": "Command Lounge",
      "x": 508.2,
      "y": 482.0,
      "w": 164,
      "icon": "M12 3l2 6 6 2-6 2-2 6-2-6-6-2 6-2z"
    }
  ]
}
const room=({leads,drafts,emailed,replied,meetings,spark})=>`<g><polygon points="19.4,480.3 696.7,871.3 696.7,856.0 19.4,465.0" fill="#e2cfbb"></polygon><polygon points="1197.2,582.3 696.7,871.3 696.7,856.0 1197.2,567.0" fill="#ead9c6"></polygon><polygon points="520.0,176.0 1197.2,567.0 696.7,856.0 19.4,465.0" fill="#f7efe6"></polygon><line x1="549.4" y1="193.0" x2="48.9" y2="482.0" stroke="#efe3d6" stroke-width="0.7"></line><line x1="578.9" y1="210.0" x2="78.3" y2="499.0" stroke="#efe3d6" stroke-width="0.7"></line><line x1="608.3" y1="227.0" x2="107.8" y2="516.0" stroke="#efe3d6" stroke-width="0.7"></line><line x1="637.8" y1="244.0" x2="137.2" y2="533.0" stroke="#efe3d6" stroke-width="0.7"></line><line x1="667.2" y1="261.0" x2="166.7" y2="550.0" stroke="#efe3d6" stroke-width="0.7"></line><line x1="696.7" y1="278.0" x2="196.1" y2="567.0" stroke="#efe3d6" stroke-width="0.7"></line><line x1="726.1" y1="295.0" x2="225.6" y2="584.0" stroke="#efe3d6" stroke-width="0.7"></line><line x1="755.6" y1="312.0" x2="255.0" y2="601.0" stroke="#efe3d6" stroke-width="0.7"></line><line x1="785.0" y1="329.0" x2="284.4" y2="618.0" stroke="#efe3d6" stroke-width="0.7"></line><line x1="814.4" y1="346.0" x2="313.9" y2="635.0" stroke="#efe3d6" stroke-width="0.7"></line><line x1="843.9" y1="363.0" x2="343.3" y2="652.0" stroke="#efe3d6" stroke-width="0.7"></line><line x1="873.3" y1="380.0" x2="372.8" y2="669.0" stroke="#efe3d6" stroke-width="0.7"></line><line x1="902.8" y1="397.0" x2="402.2" y2="686.0" stroke="#efe3d6" stroke-width="0.7"></line><line x1="932.2" y1="414.0" x2="431.7" y2="703.0" stroke="#efe3d6" stroke-width="0.7"></line><line x1="961.7" y1="431.0" x2="461.1" y2="720.0" stroke="#efe3d6" stroke-width="0.7"></line><line x1="991.1" y1="448.0" x2="490.6" y2="737.0" stroke="#efe3d6" stroke-width="0.7"></line><line x1="1020.6" y1="465.0" x2="520.0" y2="754.0" stroke="#efe3d6" stroke-width="0.7"></line><line x1="1050.0" y1="482.0" x2="549.4" y2="771.0" stroke="#efe3d6" stroke-width="0.7"></line><line x1="1079.5" y1="499.0" x2="578.9" y2="788.0" stroke="#efe3d6" stroke-width="0.7"></line><line x1="1108.9" y1="516.0" x2="608.3" y2="805.0" stroke="#efe3d6" stroke-width="0.7"></line><line x1="1138.3" y1="533.0" x2="637.8" y2="822.0" stroke="#efe3d6" stroke-width="0.7"></line><line x1="1167.8" y1="550.0" x2="667.2" y2="839.0" stroke="#efe3d6" stroke-width="0.7"></line><line x1="490.6" y1="193.0" x2="1167.8" y2="584.0" stroke="#efe3d6" stroke-width="0.7"></line><line x1="461.1" y1="210.0" x2="1138.3" y2="601.0" stroke="#efe3d6" stroke-width="0.7"></line><line x1="431.7" y1="227.0" x2="1108.9" y2="618.0" stroke="#efe3d6" stroke-width="0.7"></line><line x1="402.2" y1="244.0" x2="1079.5" y2="635.0" stroke="#efe3d6" stroke-width="0.7"></line><line x1="372.8" y1="261.0" x2="1050.0" y2="652.0" stroke="#efe3d6" stroke-width="0.7"></line><line x1="343.3" y1="278.0" x2="1020.6" y2="669.0" stroke="#efe3d6" stroke-width="0.7"></line><line x1="313.9" y1="295.0" x2="991.1" y2="686.0" stroke="#efe3d6" stroke-width="0.7"></line><line x1="284.4" y1="312.0" x2="961.7" y2="703.0" stroke="#efe3d6" stroke-width="0.7"></line><line x1="255.0" y1="329.0" x2="932.2" y2="720.0" stroke="#efe3d6" stroke-width="0.7"></line><line x1="225.6" y1="346.0" x2="902.8" y2="737.0" stroke="#efe3d6" stroke-width="0.7"></line><line x1="196.1" y1="363.0" x2="873.3" y2="754.0" stroke="#efe3d6" stroke-width="0.7"></line><line x1="166.7" y1="380.0" x2="843.9" y2="771.0" stroke="#efe3d6" stroke-width="0.7"></line><line x1="137.2" y1="397.0" x2="814.4" y2="788.0" stroke="#efe3d6" stroke-width="0.7"></line><line x1="107.8" y1="414.0" x2="785.0" y2="805.0" stroke="#efe3d6" stroke-width="0.7"></line><line x1="78.3" y1="431.0" x2="755.6" y2="822.0" stroke="#efe3d6" stroke-width="0.7"></line><line x1="48.9" y1="448.0" x2="726.1" y2="839.0" stroke="#efe3d6" stroke-width="0.7"></line><polygon points="520.0,176.0 1197.2,567.0 1197.2,410.6 520.0,19.6" fill="#f4e8dc"></polygon><polygon points="520.0,176.0 19.4,465.0 19.4,308.6 520.0,19.6" fill="#ecdccb"></polygon><polygon points="520.0,9.4 1206.1,405.5 1197.2,410.6 520.0,19.6" fill="#fbf5ee"></polygon><polygon points="520.0,9.4 520.0,19.6 19.4,308.6 10.6,303.5" fill="#fbf5ee"></polygon><polygon points="1206.1,577.2 1197.2,582.3 1197.2,410.6 1206.1,405.5" fill="#e6d4c1"></polygon><polygon points="10.6,475.2 19.4,480.3 19.4,308.6 10.6,303.5" fill="#dcc7b1"></polygon><polygon points="520.0,176.0 1197.2,567.0 1197.2,560.9 520.0,169.9" fill="#eadccd"></polygon><polygon points="520.0,176.0 19.4,465.0 19.4,458.9 520.0,169.9" fill="#e2d0bd"></polygon><polygon points="325.7,250.8 249.1,295.0 249.1,206.6 325.7,162.4" fill="#e3d3c1"></polygon><polygon points="322.1,248.8 289.2,267.8 289.2,187.6 322.1,168.5" fill="#eef4f6"></polygon><polygon points="285.6,269.8 252.6,288.9 252.6,208.6 285.6,189.6" fill="#eef4f6"></polygon><polygon points="318.3,293.5 355.1,352.1 290.3,389.5 256.5,329.2" fill="#ffffff" opacity="0.35"></polygon><polygon points="219.7,312.0 143.1,356.2 143.1,267.8 219.7,223.6" fill="#e3d3c1"></polygon><polygon points="216.1,310.0 183.2,329.0 183.2,248.8 216.1,229.7" fill="#eef4f6"></polygon><polygon points="179.6,331.0 146.6,350.1 146.6,269.8 179.6,250.8" fill="#eef4f6"></polygon><polygon points="212.3,354.7 249.1,413.3 184.3,450.7 150.5,390.4" fill="#ffffff" opacity="0.35"></polygon><polygon points="113.7,373.2 37.1,417.4 37.1,329.0 113.7,284.8" fill="#e3d3c1"></polygon><polygon points="110.1,371.2 77.1,390.2 77.1,310.0 110.1,290.9" fill="#eef4f6"></polygon><polygon points="73.6,392.2 40.6,411.3 40.6,331.0 73.6,312.0" fill="#eef4f6"></polygon><polygon points="106.3,415.9 143.1,474.5 78.3,511.9 44.5,451.6" fill="#ffffff" opacity="0.35"></polygon><polygon points="764.4,311.0 944.0,414.7 944.0,264.4 764.4,160.7" fill="#ecd9c2"></polygon><line x1="767.3" y1="312.7" x2="767.3" y2="162.4" stroke="#e0caaf" stroke-width="1.2"></line><line x1="776.8" y1="318.1" x2="776.8" y2="167.8" stroke="#e0caaf" stroke-width="1.2"></line><line x1="786.2" y1="323.6" x2="786.2" y2="173.3" stroke="#e0caaf" stroke-width="1.2"></line><line x1="795.6" y1="329.0" x2="795.6" y2="178.7" stroke="#e0caaf" stroke-width="1.2"></line><line x1="805.0" y1="334.4" x2="805.0" y2="184.2" stroke="#e0caaf" stroke-width="1.2"></line><line x1="814.4" y1="339.9" x2="814.4" y2="189.6" stroke="#e0caaf" stroke-width="1.2"></line><line x1="823.9" y1="345.3" x2="823.9" y2="195.0" stroke="#e0caaf" stroke-width="1.2"></line><line x1="833.3" y1="350.8" x2="833.3" y2="200.5" stroke="#e0caaf" stroke-width="1.2"></line><line x1="842.7" y1="356.2" x2="842.7" y2="205.9" stroke="#e0caaf" stroke-width="1.2"></line><line x1="852.1" y1="361.6" x2="852.1" y2="211.4" stroke="#e0caaf" stroke-width="1.2"></line><line x1="861.6" y1="367.1" x2="861.6" y2="216.8" stroke="#e0caaf" stroke-width="1.2"></line><line x1="871.0" y1="372.5" x2="871.0" y2="222.2" stroke="#e0caaf" stroke-width="1.2"></line><line x1="880.4" y1="378.0" x2="880.4" y2="227.7" stroke="#e0caaf" stroke-width="1.2"></line><line x1="889.8" y1="383.4" x2="889.8" y2="233.1" stroke="#e0caaf" stroke-width="1.2"></line><line x1="899.2" y1="388.8" x2="899.2" y2="238.6" stroke="#e0caaf" stroke-width="1.2"></line><line x1="908.7" y1="394.3" x2="908.7" y2="244.0" stroke="#e0caaf" stroke-width="1.2"></line><line x1="918.1" y1="399.7" x2="918.1" y2="249.4" stroke="#e0caaf" stroke-width="1.2"></line><line x1="927.5" y1="405.2" x2="927.5" y2="254.9" stroke="#e0caaf" stroke-width="1.2"></line><line x1="936.9" y1="410.6" x2="936.9" y2="260.3" stroke="#e0caaf" stroke-width="1.2"></line><polygon points="522.9,211.4 714.3,321.9 567.1,406.9 375.7,296.4" fill="#e4eee1"></polygon><polygon points="355.1,308.3 546.5,418.8 399.3,503.8 207.9,393.3" fill="#ebe7f6"></polygon><polygon points="190.2,403.5 499.4,582.0 369.8,656.8 60.7,478.3" fill="#f8e2e5"></polygon><polygon points="743.8,328.7 920.5,430.7 802.7,498.7 626.0,396.7" fill="#f0e3d2"></polygon><polygon points="941.1,442.6 1159.0,568.4 1041.2,636.4 823.3,510.6" fill="#e4edf2"></polygon><polygon points="814.4,536.1 1014.7,651.7 838.0,753.7 637.8,638.1" fill="#f3e9d6"></polygon><polygon points="520.0,593.9 817.4,765.6 687.8,840.4 390.4,668.7" fill="#e8e5f4"></polygon><ellipse cx="602.4" cy="515.7" rx="112.4" ry="64.9" fill="#f4d3c2"></ellipse><ellipse cx="602.4" cy="515.3" rx="87.4" ry="50.5" fill="#f8e0d3"></ellipse><g transform="matrix(0.866 0.5 0 1 567.1 91.0)" font-family="Geist, Inter, sans-serif"><rect x="-8" y="-38" width="196" height="64" rx="10" fill="#fbf6f0" stroke="#e7d6c3"></rect><circle cx="20" cy="-6" r="14" fill="none" stroke="#7d6cc4" stroke-width="3"></circle><circle cx="30" cy="-6" r="14" fill="none" stroke="#e0784f" stroke-width="3"></circle><text x="52" y="-2" font-size="24" font-weight="500" fill="#4a4558">Omni Office</text><text x="54" y="14" font-size="8" letter-spacing="2" fill="#8a8396">OmniDesk</text></g><polygon points="754.1,333.2 804.1,362.1 804.1,249.9 754.1,221.1" fill="#ba9f7a"></polygon><polygon points="821.8,351.9 804.1,362.1 804.1,249.9 821.8,239.8" fill="#c9ac84"></polygon><polygon points="771.8,210.9 821.8,239.8 804.1,249.9 754.1,221.1" fill="#e8cfac"></polygon><polygon points="756.4,326.1 759.2,327.7 759.2,311.3 756.4,309.7" fill="#c8664a"></polygon><polygon points="759.6,327.9 761.8,329.2 761.8,309.9 759.6,308.6" fill="#efe6d8"></polygon><polygon points="762.3,329.5 765.5,331.4 765.5,309.3 762.3,307.4" fill="#7aa07a"></polygon><polygon points="766.0,331.6 768.1,332.8 768.1,314.3 766.0,313.1" fill="#6d7fb0"></polygon><polygon points="768.5,333.1 771.1,334.6 771.1,315.2 768.5,313.7" fill="#c8664a"></polygon><polygon points="771.5,334.8 775.3,337.0 775.3,320.8 771.5,318.6" fill="#7aa07a"></polygon><polygon points="775.8,337.3 779.1,339.2 779.1,319.5 775.8,317.6" fill="#c8664a"></polygon><polygon points="779.6,339.5 782.8,341.3 782.8,323.1 779.6,321.2" fill="#7aa07a"></polygon><polygon points="783.2,341.6 785.4,342.8 785.4,321.1 783.2,319.9" fill="#a86a8c"></polygon><polygon points="785.8,343.1 788.8,344.8 788.8,325.4 785.8,323.7" fill="#a86a8c"></polygon><polygon points="789.2,345.0 792.4,346.9 792.4,326.5 789.2,324.6" fill="#6d7fb0"></polygon><polygon points="792.9,347.1 796.1,349.0 796.1,328.9 792.9,327.1" fill="#efe6d8"></polygon><polygon points="796.6,349.3 798.8,350.6 798.8,330.0 796.6,328.7" fill="#c8664a"></polygon><polygon points="799.3,350.8 802.6,352.8 802.6,333.8 799.3,331.8" fill="#4e6a74"></polygon><polygon points="754.1,326.1 804.1,355.0 804.1,353.6 754.1,324.8" fill="#c8a477"></polygon><polygon points="756.4,299.6 760.1,301.7 760.1,282.9 756.4,280.8" fill="#d58a5c"></polygon><polygon points="760.5,302.0 763.4,303.6 763.4,286.4 760.5,284.8" fill="#e1b25a"></polygon><polygon points="763.8,303.8 767.3,305.9 767.3,288.7 763.8,286.7" fill="#a86a8c"></polygon><polygon points="767.7,306.1 770.9,307.9 770.9,286.1 767.7,284.3" fill="#d58a5c"></polygon><polygon points="771.3,308.2 774.0,309.7 774.0,287.1 771.3,285.6" fill="#6d7fb0"></polygon><polygon points="774.4,310.0 777.5,311.8 777.5,295.2 774.4,293.4" fill="#efe6d8"></polygon><polygon points="778.0,312.0 780.4,313.4 780.4,294.4 778.0,293.1" fill="#c8664a"></polygon><polygon points="780.8,313.6 784.8,316.0 784.8,300.1 780.8,297.8" fill="#efe6d8"></polygon><polygon points="785.3,316.2 788.0,317.8 788.0,299.9 785.3,298.3" fill="#d58a5c"></polygon><polygon points="788.5,318.1 791.7,320.0 791.7,301.3 788.5,299.4" fill="#6d7fb0"></polygon><polygon points="792.2,320.2 796.2,322.5 796.2,303.7 792.2,301.4" fill="#6d7fb0"></polygon><polygon points="796.6,322.8 798.8,324.1 798.8,303.5 796.6,302.2" fill="#d58a5c"></polygon><polygon points="799.3,324.3 801.9,325.8 801.9,307.7 799.3,306.1" fill="#efe6d8"></polygon><polygon points="754.1,299.6 804.1,328.5 804.1,327.1 754.1,298.2" fill="#c8a477"></polygon><polygon points="756.4,273.1 758.5,274.3 758.5,255.5 756.4,254.3" fill="#e1b25a"></polygon><polygon points="759.0,274.5 762.3,276.5 762.3,257.5 759.0,255.5" fill="#7aa07a"></polygon><polygon points="762.8,276.7 766.4,278.8 766.4,262.6 762.8,260.4" fill="#7aa07a"></polygon><polygon points="766.8,279.1 769.7,280.7 769.7,258.6 766.8,256.9" fill="#d58a5c"></polygon><polygon points="770.2,281.0 772.4,282.3 772.4,263.6 770.2,262.3" fill="#a86a8c"></polygon><polygon points="772.8,282.5 776.7,284.8 776.7,263.3 772.8,261.1" fill="#a86a8c"></polygon><polygon points="777.2,285.0 780.7,287.1 780.7,264.4 777.2,262.3" fill="#4e6a74"></polygon><polygon points="781.1,287.3 785.1,289.6 785.1,273.2 781.1,270.9" fill="#e1b25a"></polygon><polygon points="785.6,289.9 788.0,291.3 788.0,271.0 785.6,269.7" fill="#c8664a"></polygon><polygon points="788.4,291.5 791.5,293.3 791.5,273.6 788.4,271.8" fill="#a86a8c"></polygon><polygon points="791.9,293.5 794.6,295.1 794.6,278.7 791.9,277.2" fill="#efe6d8"></polygon><polygon points="795.0,295.3 798.3,297.2 798.3,279.6 795.0,277.6" fill="#e1b25a"></polygon><polygon points="798.8,297.5 802.2,299.5 802.2,280.4 798.8,278.3" fill="#c8664a"></polygon><polygon points="754.1,273.1 804.1,302.0 804.1,300.6 754.1,271.7" fill="#c8a477"></polygon><polygon points="756.4,246.6 759.4,248.3 759.4,226.5 756.4,224.7" fill="#4e6a74"></polygon><polygon points="759.9,248.5 762.8,250.2 762.8,232.0 759.9,230.3" fill="#d58a5c"></polygon><polygon points="763.2,250.5 766.6,252.4 766.6,236.6 763.2,234.7" fill="#6d7fb0"></polygon><polygon points="767.0,252.7 771.1,255.0 771.1,236.4 767.0,234.1" fill="#6d7fb0"></polygon><polygon points="771.6,255.3 774.3,256.9 774.3,241.2 771.6,239.6" fill="#c8664a"></polygon><polygon points="774.8,257.1 778.0,259.0 778.0,239.7 774.8,237.8" fill="#efe6d8"></polygon><polygon points="778.4,259.2 781.8,261.2 781.8,245.3 778.4,243.4" fill="#7aa07a"></polygon><polygon points="782.2,261.4 785.5,263.3 785.5,246.9 782.2,245.0" fill="#a86a8c"></polygon><polygon points="786.0,263.6 790.0,265.9 790.0,246.1 786.0,243.8" fill="#d58a5c"></polygon><polygon points="790.4,266.2 792.7,267.5 792.7,245.9 790.4,244.5" fill="#d58a5c"></polygon><polygon points="793.2,267.8 796.2,269.5 796.2,251.9 793.2,250.1" fill="#e1b25a"></polygon><polygon points="796.7,269.8 799.0,271.1 799.0,253.2 796.7,251.9" fill="#a86a8c"></polygon><polygon points="799.4,271.4 802.4,273.1 802.4,252.6 799.4,250.9" fill="#c8664a"></polygon><polygon points="754.1,246.6 804.1,275.4 804.1,274.1 754.1,245.2" fill="#c8a477"></polygon><polygon points="807.1,363.9 857.1,392.8 857.1,280.6 807.1,251.7" fill="#ba9f7a"></polygon><polygon points="874.8,382.6 857.1,392.8 857.1,280.6 874.8,270.4" fill="#c9ac84"></polygon><polygon points="824.8,241.4 874.8,270.4 857.1,280.6 807.1,251.7" fill="#e8cfac"></polygon><polygon points="809.4,356.7 811.9,358.1 811.9,335.7 809.4,334.3" fill="#efe6d8"></polygon><polygon points="812.4,358.4 814.7,359.8 814.7,340.4 812.4,339.0" fill="#c8664a"></polygon><polygon points="815.2,360.0 818.8,362.1 818.8,344.6 815.2,342.5" fill="#6d7fb0"></polygon><polygon points="819.2,362.4 822.7,364.4 822.7,347.1 819.2,345.1" fill="#efe6d8"></polygon><polygon points="823.2,364.6 827.1,366.9 827.1,348.9 823.2,346.7" fill="#7aa07a"></polygon><polygon points="827.6,367.2 830.7,369.0 830.7,347.9 827.6,346.0" fill="#efe6d8"></polygon><polygon points="831.2,369.2 834.5,371.2 834.5,351.3 831.2,349.4" fill="#7aa07a"></polygon><polygon points="835.0,371.4 838.7,373.6 838.7,352.2 835.0,350.0" fill="#7aa07a"></polygon><polygon points="839.1,373.9 841.6,375.3 841.6,356.3 839.1,354.9" fill="#c8664a"></polygon><polygon points="842.0,375.5 846.1,377.9 846.1,356.7 842.0,354.3" fill="#d58a5c"></polygon><polygon points="846.6,378.2 849.2,379.7 849.2,359.2 846.6,357.7" fill="#efe6d8"></polygon><polygon points="849.6,379.9 852.6,381.6 852.6,359.3 849.6,357.6" fill="#efe6d8"></polygon><polygon points="853.1,381.9 857.1,384.2 857.1,366.2 853.1,363.9" fill="#7aa07a"></polygon><polygon points="807.1,356.7 857.1,385.6 857.1,384.2 807.1,355.4" fill="#c8a477"></polygon><polygon points="809.4,330.2 811.7,331.5 811.7,312.7 809.4,311.4" fill="#efe6d8"></polygon><polygon points="812.2,331.8 814.6,333.2 814.6,313.2 812.2,311.8" fill="#c8664a"></polygon><polygon points="815.1,333.4 818.1,335.2 818.1,315.0 815.1,313.3" fill="#6d7fb0"></polygon><polygon points="818.6,335.5 822.4,337.6 822.4,321.4 818.6,319.3" fill="#4e6a74"></polygon><polygon points="822.8,337.9 826.5,340.0 826.5,319.1 822.8,317.0" fill="#d58a5c"></polygon><polygon points="826.9,340.3 830.8,342.5 830.8,324.0 826.9,321.7" fill="#efe6d8"></polygon><polygon points="831.2,342.8 833.5,344.1 833.5,321.7 831.2,320.4" fill="#4e6a74"></polygon><polygon points="833.9,344.3 836.9,346.1 836.9,325.2 833.9,323.5" fill="#6d7fb0"></polygon><polygon points="837.4,346.3 840.9,348.4 840.9,331.8 837.4,329.8" fill="#e1b25a"></polygon><polygon points="841.4,348.6 843.5,349.9 843.5,330.1 841.4,328.9" fill="#d58a5c"></polygon><polygon points="843.9,350.1 847.7,352.3 847.7,335.9 843.9,333.7" fill="#d58a5c"></polygon><polygon points="848.1,352.5 851.5,354.5 851.5,336.6 848.1,334.6" fill="#e1b25a"></polygon><polygon points="852.0,354.7 854.1,356.0 854.1,334.7 852.0,333.5" fill="#6d7fb0"></polygon><polygon points="807.1,330.2 857.1,359.1 857.1,357.7 807.1,328.8" fill="#c8a477"></polygon><polygon points="809.4,303.7 812.6,305.5 812.6,283.2 809.4,281.4" fill="#4e6a74"></polygon><polygon points="813.0,305.7 817.1,308.1 817.1,291.3 813.0,289.0" fill="#7aa07a"></polygon><polygon points="817.6,308.4 819.7,309.6 819.7,292.7 817.6,291.5" fill="#7aa07a"></polygon><polygon points="820.1,309.8 823.8,311.9 823.8,294.2 820.1,292.1" fill="#4e6a74"></polygon><polygon points="824.2,312.2 828.0,314.4 828.0,298.6 824.2,296.4" fill="#efe6d8"></polygon><polygon points="828.4,314.6 832.3,316.9 832.3,296.6 828.4,294.4" fill="#4e6a74"></polygon><polygon points="832.8,317.1 836.5,319.3 836.5,297.4 832.8,295.3" fill="#e1b25a"></polygon><polygon points="837.0,319.6 840.1,321.4 840.1,302.2 837.0,300.4" fill="#c8664a"></polygon><polygon points="840.6,321.7 844.4,323.9 844.4,302.8 840.6,300.5" fill="#c8664a"></polygon><polygon points="844.9,324.1 848.5,326.2 848.5,309.8 844.9,307.7" fill="#e1b25a"></polygon><polygon points="849.0,326.5 852.0,328.3 852.0,307.5 849.0,305.8" fill="#c8664a"></polygon><polygon points="852.5,328.5 855.2,330.1 855.2,310.9 852.5,309.3" fill="#d58a5c"></polygon><polygon points="807.1,303.7 857.1,332.6 857.1,331.2 807.1,302.3" fill="#c8a477"></polygon><polygon points="809.4,277.2 813.1,279.3 813.1,263.2 809.4,261.1" fill="#c8664a"></polygon><polygon points="813.6,279.5 816.1,281.0 816.1,263.6 813.6,262.2" fill="#6d7fb0"></polygon><polygon points="816.6,281.3 819.7,283.1 819.7,263.6 816.6,261.8" fill="#6d7fb0"></polygon><polygon points="820.1,283.3 823.1,285.0 823.1,265.2 820.1,263.4" fill="#7aa07a"></polygon><polygon points="823.5,285.3 827.0,287.3 827.0,268.6 823.5,266.6" fill="#d58a5c"></polygon><polygon points="827.5,287.6 830.6,289.4 830.6,272.2 827.5,270.4" fill="#a86a8c"></polygon><polygon points="831.0,289.6 835.0,291.9 835.0,269.9 831.0,267.6" fill="#7aa07a"></polygon><polygon points="835.4,292.2 839.2,294.3 839.2,278.0 835.4,275.8" fill="#6d7fb0"></polygon><polygon points="839.7,294.6 842.5,296.3 842.5,278.6 839.7,276.9" fill="#7aa07a"></polygon><polygon points="843.0,296.5 845.9,298.2 845.9,281.3 843.0,279.6" fill="#a86a8c"></polygon><polygon points="846.4,298.5 850.0,300.6 850.0,278.6 846.4,276.5" fill="#e1b25a"></polygon><polygon points="850.5,300.8 854.5,303.1 854.5,283.0 850.5,280.7" fill="#efe6d8"></polygon><polygon points="807.1,277.2 857.1,306.1 857.1,304.7 807.1,275.8" fill="#c8a477"></polygon><polygon points="860.1,394.4 910.1,423.4 910.1,311.2 860.1,282.2" fill="#ba9f7a"></polygon><polygon points="927.8,413.1 910.1,423.4 910.1,311.2 927.8,300.9" fill="#c9ac84"></polygon><polygon points="877.8,272.1 927.8,300.9 910.1,311.2 860.1,282.2" fill="#e8cfac"></polygon><polygon points="862.4,387.3 864.8,388.7 864.8,366.8 862.4,365.4" fill="#d58a5c"></polygon><polygon points="865.2,388.9 867.8,390.4 867.8,368.0 865.2,366.5" fill="#4e6a74"></polygon><polygon points="868.2,390.6 872.1,392.9 872.1,376.4 868.2,374.1" fill="#7aa07a"></polygon><polygon points="872.5,393.1 874.9,394.5 874.9,376.0 872.5,374.6" fill="#4e6a74"></polygon><polygon points="875.4,394.8 878.1,396.4 878.1,379.6 875.4,378.0" fill="#efe6d8"></polygon><polygon points="878.6,396.6 880.8,397.9 880.8,379.9 878.6,378.6" fill="#efe6d8"></polygon><polygon points="881.3,398.2 884.5,400.0 884.5,381.4 881.3,379.6" fill="#c8664a"></polygon><polygon points="884.9,400.3 887.8,401.9 887.8,382.8 884.9,381.1" fill="#a86a8c"></polygon><polygon points="888.2,402.2 891.3,404.0 891.3,388.2 888.2,386.4" fill="#7aa07a"></polygon><polygon points="891.8,404.2 895.8,406.6 895.8,390.5 891.8,388.1" fill="#a86a8c"></polygon><polygon points="896.3,406.8 898.9,408.3 898.9,386.3 896.3,384.8" fill="#e1b25a"></polygon><polygon points="899.3,408.6 901.9,410.1 901.9,393.8 899.3,392.3" fill="#4e6a74"></polygon><polygon points="902.4,410.4 906.2,412.6 906.2,392.2 902.4,390.0" fill="#a86a8c"></polygon><polygon points="906.6,412.8 909.5,414.5 909.5,395.2 906.6,393.5" fill="#d58a5c"></polygon><polygon points="860.1,387.3 910.1,416.2 910.1,414.9 860.1,385.9" fill="#c8a477"></polygon><polygon points="862.4,360.8 865.9,362.8 865.9,346.8 862.4,344.8" fill="#c8664a"></polygon><polygon points="866.4,363.1 870.1,365.2 870.1,348.5 866.4,346.4" fill="#6d7fb0"></polygon><polygon points="870.5,365.5 873.2,367.0 873.2,351.5 870.5,350.0" fill="#6d7fb0"></polygon><polygon points="873.6,367.2 877.3,369.4 877.3,353.4 873.6,351.3" fill="#7aa07a"></polygon><polygon points="877.8,369.6 880.0,370.9 880.0,349.1 877.8,347.9" fill="#d58a5c"></polygon><polygon points="880.4,371.2 882.5,372.4 882.5,349.6 880.4,348.4" fill="#4e6a74"></polygon><polygon points="882.9,372.6 886.9,374.9 886.9,357.6 882.9,355.3" fill="#e1b25a"></polygon><polygon points="887.3,375.2 889.5,376.4 889.5,355.8 887.3,354.6" fill="#6d7fb0"></polygon><polygon points="889.9,376.7 894.0,379.0 894.0,361.7 889.9,359.4" fill="#e1b25a"></polygon><polygon points="894.4,379.3 896.9,380.7 896.9,363.1 894.4,361.6" fill="#a86a8c"></polygon><polygon points="897.3,380.9 900.5,382.8 900.5,365.9 897.3,364.1" fill="#d58a5c"></polygon><polygon points="900.9,383.0 904.0,384.8 904.0,368.2 900.9,366.4" fill="#efe6d8"></polygon><polygon points="904.5,385.1 908.2,387.2 908.2,364.5 904.5,362.3" fill="#c8664a"></polygon><polygon points="860.1,360.8 910.1,389.7 910.1,388.3 860.1,359.4" fill="#c8a477"></polygon><polygon points="862.4,334.3 864.5,335.5 864.5,314.7 862.4,313.5" fill="#7aa07a"></polygon><polygon points="865.0,335.7 868.1,337.5 868.1,320.4 865.0,318.6" fill="#d58a5c"></polygon><polygon points="868.5,337.8 870.8,339.1 870.8,317.7 868.5,316.4" fill="#4e6a74"></polygon><polygon points="871.3,339.4 874.7,341.3 874.7,321.9 871.3,320.0" fill="#4e6a74"></polygon><polygon points="875.1,341.6 879.2,343.9 879.2,326.3 875.1,324.0" fill="#7aa07a"></polygon><polygon points="879.6,344.2 883.7,346.5 883.7,328.7 879.6,326.3" fill="#e1b25a"></polygon><polygon points="884.1,346.8 887.0,348.5 887.0,330.6 884.1,328.9" fill="#c8664a"></polygon><polygon points="887.5,348.7 891.3,350.9 891.3,335.5 887.5,333.3" fill="#a86a8c"></polygon><polygon points="891.7,351.2 894.7,352.9 894.7,337.2 891.7,335.5" fill="#4e6a74"></polygon><polygon points="895.1,353.1 899.0,355.4 899.0,335.0 895.1,332.8" fill="#a86a8c"></polygon><polygon points="899.4,355.6 902.7,357.5 902.7,337.0 899.4,335.1" fill="#c8664a"></polygon><polygon points="903.1,357.8 906.1,359.5 906.1,343.0 903.1,341.3" fill="#d58a5c"></polygon><polygon points="906.6,359.8 908.7,361.0 908.7,342.9 906.6,341.7" fill="#efe6d8"></polygon><polygon points="860.1,334.3 910.1,363.2 910.1,361.8 860.1,332.9" fill="#c8a477"></polygon><polygon points="862.4,307.8 866.5,310.1 866.5,290.7 862.4,288.4" fill="#7aa07a"></polygon><polygon points="867.0,310.4 869.1,311.6 869.1,289.7 867.0,288.5" fill="#7aa07a"></polygon><polygon points="869.5,311.8 872.3,313.5 872.3,298.1 869.5,296.5" fill="#4e6a74"></polygon><polygon points="872.8,313.7 875.0,315.0 875.0,297.6 872.8,296.3" fill="#7aa07a"></polygon><polygon points="875.4,315.3 878.0,316.7 878.0,295.6 875.4,294.1" fill="#6d7fb0"></polygon><polygon points="878.5,317.0 881.1,318.5 881.1,302.5 878.5,301.0" fill="#4e6a74"></polygon><polygon points="881.5,318.8 884.8,320.6 884.8,302.4 881.5,300.5" fill="#a86a8c"></polygon><polygon points="885.2,320.9 887.9,322.4 887.9,305.4 885.2,303.9" fill="#e1b25a"></polygon><polygon points="888.3,322.7 891.8,324.7 891.8,304.0 888.3,302.0" fill="#4e6a74"></polygon><polygon points="892.2,324.9 895.8,327.0 895.8,306.3 892.2,304.2" fill="#d58a5c"></polygon><polygon points="896.3,327.3 898.6,328.7 898.6,307.9 896.3,306.6" fill="#e1b25a"></polygon><polygon points="899.1,328.9 901.2,330.1 901.2,308.6 899.1,307.4" fill="#4e6a74"></polygon><polygon points="901.7,330.4 905.3,332.5 905.3,311.1 901.7,309.0" fill="#e1b25a"></polygon><polygon points="905.7,332.7 909.6,335.0 909.6,314.1 905.7,311.8" fill="#c8664a"></polygon><polygon points="860.1,307.8 910.1,336.7 910.1,335.3 860.1,306.4" fill="#c8a477"></polygon><polygon points="726.1,400.4 802.7,444.6 802.7,420.8 726.1,376.6" fill="#c5b49e"></polygon><polygon points="829.2,429.3 802.7,444.6 802.7,420.8 829.2,405.5" fill="#d5c3ab"></polygon><polygon points="752.6,361.3 829.2,405.5 802.7,420.8 726.1,376.6" fill="#f2e3cf"></polygon><polygon points="717.3,419.1 729.1,425.9 729.1,411.6 717.3,404.8" fill="#b98c6d"></polygon><polygon points="740.8,419.1 729.1,425.9 729.1,411.6 740.8,404.8" fill="#c89776"></polygon><polygon points="729.1,398.0 740.8,404.8 729.1,411.6 717.3,404.8" fill="#d8a37f"></polygon><polygon points="758.5,442.9 770.3,449.7 770.3,435.4 758.5,428.6" fill="#b98c6d"></polygon><polygon points="782.1,442.9 770.3,449.7 770.3,435.4 782.1,428.6" fill="#c89776"></polygon><polygon points="770.3,421.8 782.1,428.6 770.3,435.4 758.5,428.6" fill="#d8a37f"></polygon><polygon points="761.4,386.8 776.2,395.3 776.2,392.6 761.4,384.1" fill="#ac573f"></polygon><polygon points="787.9,388.5 776.2,395.3 776.2,392.6 787.9,385.8" fill="#ba5e44"></polygon><polygon points="773.2,377.3 787.9,385.8 776.2,392.6 761.4,384.1" fill="#c8664a"></polygon><g transform="matrix(0.866 0.5 0 1 969.9 308.9)" font-family="Geist, Inter, sans-serif"><rect x="0" y="0" width="218" height="78" rx="8" fill="#ffffff" stroke="#dfe7ec" stroke-width="1.5"></rect><text x="10" y="15" font-size="7.5" fill="#6d7e88">Leads today</text><text x="10" y="31" font-size="15" font-weight="600" fill="#2f3d46">${leads}</text><text x="78" y="15" font-size="7.5" fill="#6d7e88">Drafts waiting</text><text x="78" y="31" font-size="15" font-weight="600" fill="#2f3d46">${drafts}</text><text x="150" y="15" font-size="7.5" fill="#6d7e88">Emailed</text><text x="150" y="31" font-size="15" font-weight="600" fill="#2f3d46">${emailed}</text><text x="10" y="48" font-size="7.5" fill="#6d7e88">Replied</text><text x="10" y="63" font-size="13" font-weight="600" fill="#2f3d46">${replied}</text><text x="78" y="48" font-size="7.5" fill="#6d7e88">Meetings</text><text x="78" y="63" font-size="13" font-weight="600" fill="#2f3d46">${meetings}</text><polyline points="${spark}" fill="none" stroke="#e0784f" stroke-width="1.8" stroke-linejoin="round"></polyline></g><polygon points="469.9,527.9 584.8,594.2 584.8,579.9 469.9,513.6" fill="#c4785a"></polygon><polygon points="603.9,583.2 584.8,594.2 584.8,579.9 603.9,568.9" fill="#d48261"></polygon><polygon points="489.1,502.6 603.9,568.9 584.8,579.9 469.9,513.6" fill="#f0a283"></polygon><polygon points="468.5,514.5 583.3,580.8 583.3,562.8 468.5,496.4" fill="#ba694b"></polygon><polygon points="592.1,575.7 583.3,580.8 583.3,562.8 592.1,557.7" fill="#c97251"></polygon><polygon points="477.3,491.3 592.1,557.7 583.3,562.8 468.5,496.4" fill="#e8916e"></polygon><polygon points="583.3,595.0 603.9,607.0 603.9,592.7 583.3,580.8" fill="#c4785a"></polygon><polygon points="717.3,541.5 603.9,607.0 603.9,592.7 717.3,527.2" fill="#d48261"></polygon><polygon points="696.7,515.3 717.3,527.2 603.9,592.7 583.3,580.8" fill="#f0a283"></polygon><polygon points="596.6,588.4 605.4,593.5 605.4,575.5 596.6,570.4" fill="#ba694b"></polygon><polygon points="718.8,528.1 605.4,593.5 605.4,575.5 718.8,510.1" fill="#c97251"></polygon><polygon points="709.9,504.9 718.8,510.1 605.4,575.5 596.6,570.4" fill="#e8916e"></polygon><ellipse cx="580.4" cy="513.5" rx="22.9" ry="13.2" fill="#efe6da"></ellipse><polygon points="567.1,505.8 593.6,521.1 593.6,536.4 567.1,521.1" fill="#e2d6c6" opacity="0"></polygon><rect x="577.4" y="513.5" width="6" height="15" fill="#d8ccbb"></rect><ellipse cx="580.4" cy="513.1" rx="22.9" ry="13.2" fill="#f7f1e9"></ellipse><polygon points="571.5,511.1 581.8,517.0 581.8,511.9 571.5,506.0" fill="#6b5ca8"></polygon><polygon points="589.2,512.8 581.8,517.0 581.8,511.9 589.2,507.7" fill="#7464b6"></polygon><polygon points="578.9,501.7 589.2,507.7 581.8,511.9 571.5,506.0" fill="#7d6cc4"></polygon><polygon points="500.6,201.5 517.1,211.0 517.1,194.0 500.6,184.5" fill="#c8bdae"></polygon><polygon points="533.5,201.5 517.1,211.0 517.1,194.0 533.5,184.5" fill="#d8ccbc"></polygon><polygon points="517.1,175.0 533.5,184.5 517.1,194.0 500.6,184.5" fill="#e9dccb"></polygon><ellipse cx="502.7" cy="154.4" rx="9.9" ry="16.5" transform="rotate(-29 502.7 154.4)" fill="#7fa37a"></ellipse><ellipse cx="526.3" cy="152.7" rx="9.9" ry="16.5" transform="rotate(18 526.3 152.7)" fill="#6b9168"></ellipse><ellipse cx="514.1" cy="160.7" rx="9.9" ry="16.5" transform="rotate(-6 514.1 160.7)" fill="#8db487"></ellipse><ellipse cx="525.5" cy="162.4" rx="9.9" ry="16.5" transform="rotate(17 525.5 162.4)" fill="#5f8a5d"></ellipse><ellipse cx="506.7" cy="162.9" rx="9.9" ry="16.5" transform="rotate(-21 506.7 162.9)" fill="#7fa37a"></ellipse><ellipse cx="520.3" cy="154.9" rx="9.9" ry="16.5" transform="rotate(6 520.3 154.9)" fill="#6b9168"></ellipse><ellipse cx="508.9" cy="153.7" rx="9.9" ry="16.5" transform="rotate(-16 508.9 153.7)" fill="#8db487"></ellipse><polygon points="908.4,443.8 924.9,453.3 924.9,436.3 908.4,426.8" fill="#c8bdae"></polygon><polygon points="941.4,443.8 924.9,453.3 924.9,436.3 941.4,426.8" fill="#d8ccbc"></polygon><polygon points="924.9,417.2 941.4,426.8 924.9,436.3 908.4,426.8" fill="#e9dccb"></polygon><ellipse cx="912.7" cy="400.9" rx="9.0" ry="15.0" transform="rotate(-24 912.7 400.9)" fill="#7fa37a"></ellipse><ellipse cx="930.1" cy="396.0" rx="9.0" ry="15.0" transform="rotate(11 930.1 396.0)" fill="#6b9168"></ellipse><ellipse cx="922.1" cy="400.7" rx="9.0" ry="15.0" transform="rotate(-6 922.1 400.7)" fill="#8db487"></ellipse><ellipse cx="935.1" cy="398.2" rx="9.0" ry="15.0" transform="rotate(21 935.1 398.2)" fill="#5f8a5d"></ellipse><ellipse cx="917.0" cy="397.0" rx="9.0" ry="15.0" transform="rotate(-16 917.0 397.0)" fill="#7fa37a"></ellipse><ellipse cx="927.1" cy="407.6" rx="9.0" ry="15.0" transform="rotate(4 927.1 407.6)" fill="#6b9168"></ellipse><ellipse cx="918.7" cy="397.1" rx="9.0" ry="15.0" transform="rotate(-12 918.7 397.1)" fill="#8db487"></ellipse><polygon points="544.7,415.7 561.2,425.2 561.2,408.2 544.7,398.7" fill="#c8bdae"></polygon><polygon points="577.7,415.7 561.2,425.2 561.2,408.2 577.7,398.7" fill="#d8ccbc"></polygon><polygon points="561.2,389.2 577.7,398.7 561.2,408.2 544.7,398.7" fill="#e9dccb"></polygon><ellipse cx="552.6" cy="371.8" rx="8.1" ry="13.5" transform="rotate(-17 552.6 371.8)" fill="#7fa37a"></ellipse><ellipse cx="569.0" cy="375.4" rx="8.1" ry="13.5" transform="rotate(16 569.0 375.4)" fill="#6b9168"></ellipse><ellipse cx="559.1" cy="375.6" rx="8.1" ry="13.5" transform="rotate(-4 559.1 375.6)" fill="#8db487"></ellipse><ellipse cx="571.1" cy="371.5" rx="8.1" ry="13.5" transform="rotate(20 571.1 371.5)" fill="#5f8a5d"></ellipse><ellipse cx="551.6" cy="373.2" rx="8.1" ry="13.5" transform="rotate(-19 551.6 373.2)" fill="#7fa37a"></ellipse><ellipse cx="563.0" cy="380.4" rx="8.1" ry="13.5" transform="rotate(4 563.0 380.4)" fill="#6b9168"></ellipse><ellipse cx="555.7" cy="371.8" rx="8.1" ry="13.5" transform="rotate(-11 555.7 371.8)" fill="#8db487"></ellipse><polygon points="1010.0,641.8 1026.5,651.3 1026.5,634.3 1010.0,624.8" fill="#c8bdae"></polygon><polygon points="1042.9,641.8 1026.5,651.3 1026.5,634.3 1042.9,624.8" fill="#d8ccbc"></polygon><polygon points="1026.5,615.3 1042.9,624.8 1026.5,634.3 1010.0,624.8" fill="#e9dccb"></polygon><ellipse cx="1016.3" cy="597.7" rx="9.0" ry="15.0" transform="rotate(-20 1016.3 597.7)" fill="#7fa37a"></ellipse><ellipse cx="1031.7" cy="605.8" rx="9.0" ry="15.0" transform="rotate(11 1031.7 605.8)" fill="#6b9168"></ellipse><ellipse cx="1024.3" cy="596.0" rx="9.0" ry="15.0" transform="rotate(-4 1024.3 596.0)" fill="#8db487"></ellipse><ellipse cx="1037.5" cy="596.0" rx="9.0" ry="15.0" transform="rotate(22 1037.5 596.0)" fill="#5f8a5d"></ellipse><ellipse cx="1017.4" cy="598.5" rx="9.0" ry="15.0" transform="rotate(-18 1017.4 598.5)" fill="#7fa37a"></ellipse><ellipse cx="1028.9" cy="599.3" rx="9.0" ry="15.0" transform="rotate(5 1028.9 599.3)" fill="#6b9168"></ellipse><ellipse cx="1020.8" cy="592.5" rx="9.0" ry="15.0" transform="rotate(-11 1020.8 592.5)" fill="#8db487"></ellipse><polygon points="172.3,391.0 188.7,400.6 188.7,383.6 172.3,374.0" fill="#c8bdae"></polygon><polygon points="205.2,391.1 188.7,400.6 188.7,383.6 205.2,374.1" fill="#d8ccbc"></polygon><polygon points="188.7,364.5 205.2,374.1 188.7,383.6 172.3,374.0" fill="#e9dccb"></polygon><ellipse cx="180.2" cy="343.8" rx="8.1" ry="13.5" transform="rotate(-17 180.2 343.8)" fill="#7fa37a"></ellipse><ellipse cx="196.4" cy="357.6" rx="8.1" ry="13.5" transform="rotate(15 196.4 357.6)" fill="#6b9168"></ellipse><ellipse cx="186.6" cy="346.0" rx="8.1" ry="13.5" transform="rotate(-4 186.6 346.0)" fill="#8db487"></ellipse><ellipse cx="199.9" cy="351.4" rx="8.1" ry="13.5" transform="rotate(22 199.9 351.4)" fill="#5f8a5d"></ellipse><ellipse cx="180.7" cy="354.8" rx="8.1" ry="13.5" transform="rotate(-16 180.7 354.8)" fill="#7fa37a"></ellipse><ellipse cx="191.5" cy="354.8" rx="8.1" ry="13.5" transform="rotate(6 191.5 354.8)" fill="#6b9168"></ellipse><ellipse cx="182.2" cy="355.8" rx="8.1" ry="13.5" transform="rotate(-13 182.2 355.8)" fill="#8db487"></ellipse></g>`
const seat=a=>`<g transform="translate(${a.x} ${a.y})" opacity="${a.opacity}" class="suiteDesk" tabindex="0" role="button" data-seat="${a.id}" aria-label="${a.label}" style="cursor: pointer"><ellipse cx="-10.3" cy="5.9" rx="60.4" ry="34.9" fill="${a.ringFill}" stroke="${a.ring}" stroke-width="2"></ellipse><polygon points="-31.8,-6.1 10.6,18.4 10.6,-6.1 -31.8,-30.6" fill="#e3d3be"></polygon><polygon points="34.7,4.4 10.6,18.4 10.6,-6.1 34.7,-20.1" fill="#ebdcc8"></polygon><polygon points="-7.7,-44.5 34.7,-20.1 10.6,-6.1 -31.8,-30.6" fill="#fbf4ea"></polygon><polygon points="5.3,-29.9 9.4,-27.5 9.4,-33.7 5.3,-36.0" fill="#494650"></polygon><polygon points="11.8,-28.9 9.4,-27.5 9.4,-33.7 11.8,-35.0" fill="#4f4c57"></polygon><polygon points="7.7,-37.4 11.8,-35.0 9.4,-33.7 5.3,-36.0" fill="#55525e"></polygon><polygon points="-4.1,-42.5 21.8,-27.5 21.8,-45.2 -4.1,-60.2" fill="#36333d"></polygon><polygon points="24.1,-28.9 21.8,-27.5 21.8,-45.2 24.1,-46.6" fill="#3a3742"></polygon><polygon points="-1.8,-61.5 24.1,-46.6 21.8,-45.2 -4.1,-60.2" fill="#3f3c48"></polygon><polygon points="-2.4,-43.5 20.0,-30.6 20.0,-44.2 -2.4,-57.1" fill="${a.screen}"></polygon><line class="${a.lnClass}" style="animation-delay: ${a.delay0}" x1="-0.0" y1="-52.3" x2="14.7" y2="-43.8" stroke="${a.lineColor}" stroke-width="1.6" stroke-linecap="round"></line><line class="${a.lnClass}" style="animation-delay: ${a.delay1}" x1="-0.0" y1="-48.9" x2="10.6" y2="-42.8" stroke="${a.lineColor}" stroke-width="1.6" stroke-linecap="round"></line><line class="${a.lnClass}" style="animation-delay: ${a.delay2}" x1="-0.0" y1="-45.5" x2="12.9" y2="-38.1" stroke="${a.lineColor}" stroke-width="1.6" stroke-linecap="round"></line><polygon points="-12.4,-27.5 5.3,-17.3 5.3,-18.4 -12.4,-28.6" fill="#b8aea2"></polygon><polygon points="11.2,-20.7 5.3,-17.3 5.3,-18.4 11.2,-21.8" fill="#c7bcaf"></polygon><polygon points="-6.5,-32.0 11.2,-21.8 5.3,-18.4 -12.4,-28.6" fill="#d6cbbd"></polygon><polygon points="11.8,-17.0 15.3,-15.0 15.3,-19.7 11.8,-21.8" fill="#d9cfc2"></polygon><polygon points="18.8,-17.0 15.3,-15.0 15.3,-19.7 18.8,-21.8" fill="#e6ddd2"></polygon><polygon points="15.3,-23.8 18.8,-21.8 15.3,-19.7 11.8,-21.8" fill="${a.mug}"></polygon><path d="M-28.6,-9.7 L-30.0,-31.6 Q-23.0,-34.9 -15.9,-23.5 L-17.4,-3.2 Z" fill="${a.shirt}"></path><line x1="-27.1" y1="-29.9" x2="-6.5" y2="-28.2" stroke="${a.shirtDark}" stroke-width="5" stroke-linecap="round"></line><line x1="-14.1" y1="-22.4" x2="1.8" y2="-23.5" stroke="${a.shirtDark}" stroke-width="5" stroke-linecap="round"></line><rect x="-25.5" y="-35.9" width="5" height="6" fill="${a.skin}"></rect><circle cx="-23.6" cy="-38.1" r="7.5" fill="${a.skin}"></circle><path d="M-31.4,-37.1 A7.8,7.8 0 1 1 -15.8,-37.1 Q-23.6,-31.1 -31.4,-37.1 Z" fill="${a.hair}"></path><polygon points="-38.9,-2.0 -20.0,8.8 -20.0,5.4 -38.9,-5.4" fill="${a.chairDark}"></polygon><polygon points="-7.7,1.7 -20.0,8.8 -20.0,5.4 -7.7,-1.7" fill="${a.chairMid}"></polygon><polygon points="-26.5,-12.6 -7.7,-1.7 -20.0,5.4 -38.9,-5.4" fill="${a.chair}"></polygon><polygon points="-40.0,-4.1 -22.4,6.1 -22.4,-11.6 -40.0,-21.8" fill="${a.chairDark}"></polygon><polygon points="-20.0,4.8 -22.4,6.1 -22.4,-11.6 -20.0,-12.9" fill="${a.chairMid}"></polygon><polygon points="-37.7,-23.1 -20.0,-12.9 -22.4,-11.6 -40.0,-21.8" fill="${a.chair}"></polygon><rect x="-25.1" y="0.0" width="3" height="10" fill="#b9ab9a"></rect><g transform="translate(10.0 -62.2)"><rect x="-17" y="-9" width="34" height="17" rx="8.5" fill="#ffffff" stroke="#e6d9ca"></rect><circle cx="-8" cy="-0.5" r="3" fill="${a.dot}"></circle><text x="4" y="3.5" text-anchor="middle" font-family="Geist, Inter, sans-serif" font-size="10" font-weight="600" fill="#3c3846">${a.id}</text></g><g class="bob" display="${a.askDisplay}"><circle cx="-8.8" cy="-47.6" r="9.5" fill="#f2b51d" stroke="#ffffff" stroke-width="2"></circle><text x="-8.8" y="-43.6" text-anchor="middle" font-family="Geist, Inter, sans-serif" font-size="12" font-weight="700" fill="#4a3300">?</text></g><ellipse cx="-8.8" cy="-21.3" rx="44" ry="40" fill="transparent"></ellipse></g>`
const label=z=>`<g transform="translate(${z.x} ${z.y})" tabindex="0" role="button" data-area="${z.key}" aria-label="${z.name}" style="cursor: pointer">
<rect x="${z.left}" y="-16" width="${z.w}" height="32" rx="16" fill="${z.bg}" stroke="${z.border}"></rect>
<g transform="translate(${z.iconX} -8) scale(0.66)"><path d="${z.icon}" fill="none" stroke="${z.fg}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"></path></g>
<text x="${z.textX}" y="5" font-family="Geist, Inter, sans-serif" font-size="14" font-weight="500" fill="${z.fg}">${z.name}</text>
</g>`
const foreground=`<g><polygon points="678.7,831.3 695.2,840.9 695.2,823.9 678.7,814.3" fill="#c8bdae"></polygon><polygon points="711.7,831.3 695.2,840.9 695.2,823.9 711.7,814.3" fill="#d8ccbc"></polygon><polygon points="695.2,804.8 711.7,814.3 695.2,823.9 678.7,814.3" fill="#e9dccb"></polygon><ellipse cx="682.2" cy="776.1" rx="10.3" ry="17.2" transform="rotate(-26 682.2 776.1)" fill="#7fa37a"></ellipse><ellipse cx="701.8" cy="778.6" rx="10.3" ry="17.2" transform="rotate(13 701.8 778.6)" fill="#6b9168"></ellipse><ellipse cx="692.3" cy="777.3" rx="10.3" ry="17.2" transform="rotate(-6 692.3 777.3)" fill="#8db487"></ellipse><ellipse cx="708.0" cy="789.4" rx="10.3" ry="17.2" transform="rotate(26 708.0 789.4)" fill="#5f8a5d"></ellipse><ellipse cx="681.3" cy="784.7" rx="10.3" ry="17.2" transform="rotate(-28 681.3 784.7)" fill="#7fa37a"></ellipse><ellipse cx="697.4" cy="793.6" rx="10.3" ry="17.2" transform="rotate(4 697.4 793.6)" fill="#6b9168"></ellipse><ellipse cx="687.2" cy="785.4" rx="10.3" ry="17.2" transform="rotate(-16 687.2 785.4)" fill="#8db487"></ellipse><polygon points="374.0,657.1 390.4,666.6 390.4,649.6 374.0,640.1" fill="#c8bdae"></polygon><polygon points="406.9,657.1 390.4,666.6 390.4,649.6 406.9,640.1" fill="#d8ccbc"></polygon><polygon points="390.4,630.6 406.9,640.1 390.4,649.6 374.0,640.1" fill="#e9dccb"></polygon><ellipse cx="380.9" cy="620.9" rx="8.5" ry="14.2" transform="rotate(-19 380.9 620.9)" fill="#7fa37a"></ellipse><ellipse cx="396.6" cy="618.2" rx="8.5" ry="14.2" transform="rotate(12 396.6 618.2)" fill="#6b9168"></ellipse><ellipse cx="387.7" cy="623.0" rx="8.5" ry="14.2" transform="rotate(-6 387.7 623.0)" fill="#8db487"></ellipse><ellipse cx="401.2" cy="610.2" rx="8.5" ry="14.2" transform="rotate(22 401.2 610.2)" fill="#5f8a5d"></ellipse><ellipse cx="382.7" cy="608.9" rx="8.5" ry="14.2" transform="rotate(-16 382.7 608.9)" fill="#7fa37a"></ellipse><ellipse cx="393.1" cy="609.3" rx="8.5" ry="14.2" transform="rotate(5 393.1 609.3)" fill="#6b9168"></ellipse><ellipse cx="384.5" cy="617.3" rx="8.5" ry="14.2" transform="rotate(-12 384.5 617.3)" fill="#8db487"></ellipse><polygon points="44.2,466.7 60.7,476.2 60.7,459.2 44.2,449.7" fill="#c8bdae"></polygon><polygon points="77.1,466.7 60.7,476.2 60.7,459.2 77.1,449.7" fill="#d8ccbc"></polygon><polygon points="60.7,440.2 77.1,449.7 60.7,459.2 44.2,449.7" fill="#e9dccb"></polygon><ellipse cx="50.1" cy="415.7" rx="9.0" ry="15.0" transform="rotate(-21 50.1 415.7)" fill="#7fa37a"></ellipse><ellipse cx="68.0" cy="425.9" rx="9.0" ry="15.0" transform="rotate(15 68.0 425.9)" fill="#6b9168"></ellipse><ellipse cx="58.3" cy="427.3" rx="9.0" ry="15.0" transform="rotate(-5 58.3 427.3)" fill="#8db487"></ellipse><ellipse cx="68.5" cy="430.1" rx="9.0" ry="15.0" transform="rotate(16 68.5 430.1)" fill="#5f8a5d"></ellipse><ellipse cx="48.9" cy="427.1" rx="9.0" ry="15.0" transform="rotate(-24 48.9 427.1)" fill="#7fa37a"></ellipse><ellipse cx="63.7" cy="427.7" rx="9.0" ry="15.0" transform="rotate(6 63.7 427.7)" fill="#6b9168"></ellipse><ellipse cx="54.5" cy="423.5" rx="9.0" ry="15.0" transform="rotate(-12 54.5 423.5)" fill="#8db487"></ellipse></g>`
let data, selected='', area='', filter='all', updated=0
const colors={
  working:['Working','#e8efff','#8ea2d8','#2f8a55'],
  ask:['Needs your answer','#fff1c2','#d6a72a','#f2b51d'],
  idle:['Waiting','#f1ede6','#c9bfb2','#e0a43a'],
  paused:['Paused','#d9d6d2','#b4afaa','#9a9590']
}
async function load(){
  try{
    data=await api('office',{sub:'studio'},{timeout:10000})
    updated=Date.now()
  }catch(error){
    updated=0
    const live=document.querySelector('.studioTop .studioPill')
    if(live)live.textContent='Updates delayed'
    throw error
  }
}
function status(a){
  if(a.question)return 'ask'
  if(a.control!=='On'||data.paused)return 'paused'
  return a.state==='Running'?'working':'idle'
}
function questionText(text){
  if(!text)return ''
  const raw=text.replace(/^#\d+\s*/,'')
  if(raw.includes('WinError 10013'))return 'Windows blocked the network connection. Open chat for details.'
  const field=raw.match(/['"]what['"]:\s*['"]([^'"]+)/)
  return field ? field[1] : text
}
function matches(a,k){
  return k==='all'||a.mode===k||(k==='paused'&&a.mode==='idle')
}
function desk(a,i){
  const [,screen,lineColor,dot]=colors[a.mode]
  const picked=selected===a.id
  const visible=matches(a,filter)&&(!area||area===a.zone)
  return seat({...a,screen,lineColor,dot,label:esc(a.id+' '+a.name+' · '+colors[a.mode][0]),
    opacity:visible?(a.mode==='paused'?.6:1):.25,lnClass:a.mode==='working'?'ln':a.mode==='ask'?'qmark':'',
    askDisplay:a.mode==='ask'?'inline':'none',ring:picked?'#cc3f1b':'transparent',
    ringFill:picked?'#cc3f1b1e':'transparent',delay0:i%5*.4+'s',delay1:i%5*.4+.5+'s',delay2:i%5*.4+1+'s'})
}
function zone(z){
  const on=z.key===area,left=-z.w/2
  return label({...z,left,iconX:left+16,textX:left+38,bg:on?'#cc3f1b':'white',
    fg:on?'white':'#2f2b36',border:on?'#cc3f1b':'#e6d9ca'})
}
function commands(p){
  const form=p?cmdBox(p.id,'Tell '+p.id+' '+p.name+'…'):cmdBox('team','Tell the team…')
  return '<details class="studioCommand"><summary>'+(p?'Give an instruction':'Tell the team')+'</summary>'+form+'</details>'
}
function panel(rows){
  const a=rows.find(r=>r.id===selected)
  const asks=rows.filter(d=>d.question)
  const metric=(label,n)=>`<div><small>${label}</small><b>${n}</b></div>`
  const totals=`<div class="studioMetrics totals">${metric('Leads today',nf(data.counts.leads))}${metric('Emailed today',nf(data.counts.sent))}</div>`
  if(!a)return `${commands()}<h2>Needs you · ${asks.length}</h2>${asks.map(r=>`<button class="studioQuestion" data-seat="${r.id}"><b>${r.id} · ${esc(r.name)}</b><span>${esc(r.question)}</span></button>`).join('')||'<p>No open questions. Select a desk to view its work.</p>'}${totals}`
  const duration=a.seconds>=60?(a.seconds/60).toFixed(1)+' min':Math.round(a.seconds||0)+' s'
  return `<div class="studioName"><b style="background:${a.shirt}">${a.id}</b><div><h2>${esc(a.name)}</h2><small>${esc(a.zoneName)} · ${esc(a.assigned||a.model)}</small></div><button data-seat="" aria-label="Close">×</button></div>
    <strong class="studioPill ${a.mode}">${colors[a.mode][0]}</strong>
    <div class="studioTask"><small>${a.question?'Question for you':a.task?'Working on':'Status'}</small>${esc(a.question||a.task||a.last_error||a.next_action||a.state)}</div>
    <div class=studioMetrics>${metric('Done today',nf(a.today))}${metric('Failed',nf(a.failed))}${metric('Avg time',a.done?duration:'—')}</div>
    ${a.question?'<button data-action="answer">Answer question</button>':''}
    <button class=studioChat data-action="chat">Open chat with agent ${a.id}</button>
    <button data-action="control">${a.control==='On'?'Pause':'Resume'} agent</button>
    <button data-action="manage">Manage agent</button>${commands(a)}${totals}`
}
function mount(){
  const host=document.getElementById('office')
  if(!host||!data)return
  const rows=layout.agents.map(pos=>{
    const a=data.agents.find(r=>r.id===pos.id)
    return {...pos,...a,question:questionText(a.question),mode:status(a)}
  })
  const filters=[['all','All'],['ask','Needs you'],['working','Working'],['paused','Paused or waiting']]
  const {leads,drafts,sent:emailed,replies:replied,meetings}=data.counts
  const spark=data.daily.map((n,i)=>(140+i*11)+','+(66-22*n/Math.max(1,...data.daily))).join(' ')
  const expanded=host.querySelector('.studioCommand')?.open
  const old=host.querySelector('.studioPanel')?.scrollTop||0
  const scroll=host.querySelector('.studioMap')?.scrollLeft||0
  const focused=host.contains(document.activeElement)?document.activeElement.getAttribute('aria-label'):null
  host.innerHTML=`<div class="studioTop"><h1>Omni Office</h1>
    <span class=studioPill>${Date.now()-updated<15000?'● Live · updated just now':'Updates delayed'}</span>
    <button class=studioTurn onclick="go('rotation')">${data.company?'Working for '+esc(data.company)+' · '+Math.ceil(data.left/60)+' min left':'No active turn'}</button>
    <div class=studioFilters><select aria-label="Find a desk" onchange="this.closest('#office').querySelector('[data-seat=&quot;'+this.value+'&quot;]')?.dispatchEvent(new MouseEvent('click',{bubbles:true}))"><option value="">Find a desk</option>${rows.map(a=>`<option value="${a.id}">${a.id} · ${esc(a.name)}</option>`).join('')}</select>${filters.map(([k,n])=>`<button data-filter="${k}" aria-pressed="${k===filter}">${n} <b>${rows.filter(a=>matches(a,k)).length}</b></button>`).join('')}</div></div>
    <div class=studioLayout><div class=studioFloor><div class=studioMap>
    <svg viewBox="0 0 1220 880" role="group" aria-label="Office floor">${room({leads,drafts,emailed,replied,meetings,spark})}${rows.map(desk).join('')}${foreground}${layout.zones.map(zone).join('')}</svg></div>
    <div class=studioLegend>${Object.values(colors).map(([name,,,dot])=>`<span><i style="background:${dot}"></i>${name}</span>`).join('')}<span>Choose a desk or focus an area</span></div></div>
    <aside class=studioPanel>${panel(rows)}</aside></div>`
  if(expanded)host.querySelector('.studioCommand').open=true
  host.querySelector('.studioPanel').scrollTop=old
  host.querySelector('.studioMap').scrollLeft=scroll
  if(focused)host.querySelector('[aria-label="'+CSS.escape(focused)+'"]')?.focus({preventScroll:true})
  host.onkeydown=e=>{
    if(e.target.matches('g[role=button]')&&['Enter',' '].includes(e.key)){
      e.preventDefault()
      e.target.dispatchEvent(new MouseEvent('click',{bubbles:true}))
    }
  }
  host.onclick=async e=>{
    const el=e.target.closest('[data-seat],[data-area],[data-filter],[data-action]')
    if(!el)return
    const d=el.dataset
    if('seat' in d)selected=d.seat
    if(d.area)area=area===d.area?'':d.area
    if(d.filter){filter=d.filter;area=''}
    if(d.action==='chat'||d.action==='answer'){
      MSG.thread=selected
      MSG.view=null
      go('messages')
      return
    }
    if(d.action==='manage'){
      AG={agents:data.agents}
      return agentManage(selected)
    }
    if(d.action==='control'){
      const a=rows.find(r=>r.id===selected)
      el.disabled=true
      try{
        await api('agents',{sub:a.control==='On'?'stop':'start',agent:a.id})
        await load()
      }catch(error){toast(error.message)}
    }
    mount()
    if(d.seat&&innerWidth<850)host.querySelector('.studioPanel').scrollIntoView({block:'nearest'})
  }
}
return {load,mount}
})()
