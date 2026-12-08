from property_room import MaintenanceRequest, inspection_reminder


def test_due_inspection_creates_tenant_reminder():
    request = MaintenanceRequest("mr-104", "tenant-7", "Leaking kitchen tap", True)
    assert inspection_reminder(request) == "remind:tenant-7:mr-104"


def test_no_due_inspection_stays_quiet():
    request = MaintenanceRequest("mr-105", "tenant-7", "Replace filter", False)
    assert inspection_reminder(request) == "no-reminder"
