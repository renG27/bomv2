{
    'name': 'BOM Development',
    'version': '16.0.1.0.0',
    'summary': 'A worksheet to design and develop Bill of Materials from scratch with an approval workflow.',
    'author': 'DPS-2025',
    'category': 'R&D', 
    'depends': [
        'project', 
        'mrp',
    ],
    'data': [
        'security/bom_development_security.xml',
        'security/ir.model.access.csv',
        'views/bom_rejection_wizard_view.xml',
        'views/bom_development_view.xml',
        'views/bom_eco_view.xml',
    ],
    'installable': True,
    'application': True, 
    'icon': '/bom_development/static/description/icon.png',
}