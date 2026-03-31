import pytest
from src.core.base_test import BaseTest
from src.database.db_validator import DBValidator

class TestDBValidation(BaseTest):

    @pytest.fixture(autouse=True)
    def setup(self, db):
        self.db = db

    @pytest.mark.db
    def test_session_insert_and_retrieve(self):
        """Test session data is correctly stored"""
        import uuid
        session_id = str(uuid.uuid4())

        self.db.insert_session(session_id, "test_user", "active")
        assert self.db.session_exists(session_id), "Session not found in DB"

        sessions = self.db.get_all_sessions()
        assert len(sessions) > 0
        print(f"✅ Session DB test passed. Total sessions: {len(sessions)}")

    @pytest.mark.db
    def test_order_insert_and_retrieve(self):
        """Test order data is correctly stored"""
        import uuid
        order_id = str(uuid.uuid4())

        self.db.insert_order(order_id, "test_user", 3, 49.99)
        assert self.db.order_exists(order_id), "Order not found in DB"
        print(f"✅ Order DB test passed")

    @pytest.mark.db
    def test_api_log_and_stats(self):
        """Test API logs and stats calculation"""
        self.db.log_api_call("/test", "GET", 200, 0.342)
        self.db.log_api_call("/test", "POST", 201, 0.156)

        stats = self.db.get_api_stats()
        assert stats["total_calls"] > 0
        assert stats["avg_response_time"] > 0
        print(f"✅ API stats: {stats}")

    @pytest.mark.db
    def test_duplicate_session_handling(self):
        """Test multiple sessions can exist"""
        import uuid
        id1 = str(uuid.uuid4())
        id2 = str(uuid.uuid4())

        self.db.insert_session(id1, "user1")
        self.db.insert_session(id2, "user2")

        assert self.db.session_exists(id1)
        assert self.db.session_exists(id2)
        print("✅ Multiple sessions test passed")
