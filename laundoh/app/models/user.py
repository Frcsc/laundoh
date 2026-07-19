from sqlalchemy import JSON,Column, Index, Integer, Integer, String, String


from app.models.base import Base


class User(Base):
    __tablename__ = 'user'
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=True)
    email = Column(String, unique=True)
    custom_fields = Column(
        JSON, nullable=True
    )  
    phone_number = Column(
        String, 
        nullable=False, 
        index=True, 
        unique=True
    ) 

    __table_args__ = (
        Index(
            "idx_user_email_phone", "email", "phone_number"
        ),  # Composite index to speed up searches by email/phone
    )

class UserProfile(Base):
    __tablename__ = 'user_profile'
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=False, unique=True)
    address = Column(String, nullable=True)
    date_of_birth = Column(String, nullable=True)
    profile_picture_url = Column(String, nullable=True)

    __table_args__ = (
        Index(
            "idx_user_profile_user_id", "user_id"
        ),  # Index to speed up searches by user_id
    )