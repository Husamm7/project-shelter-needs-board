--للصلاحيات

    user_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    username VARCHAR(100) NOT NULL UNIQUE,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(20) NOT NULL
        CHECK (role IN ('ADMIN', 'SHELTER', 'ORGANIZATION')),
    shelter_id BIGINT,
    organization_id BIGINT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (shelter_id)
        REFERENCES shelters(shelter_id),

    FOREIGN KEY (organization_id)
        REFERENCES organizations(organization_id)
);




 --جدول مراكز ايواء سيحتوي على مركز و خصائصه
CREATE TABLE shelters(
    shelter_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY ,
    name VARCHAR(200)NOT NULL UNIQUE,
    location VARCHAR(250) NOT NULL , 
    capacity INTEGER NOT NULL CHECK(capacity>0),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
-- يمثل الاحتاجات لكل  مركز . حيث بحتوي على معلومات الازمة
CREATE TABLE needs(
    need_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY ,
    shelter_id BIGINT NOT NULL,
    description TEXT NOT NULL,
    category VARCHAR(100) NOT NULL , 
    quantity NUMERIC(12,2) NOT NULL CHECK(quantity>0),
    unit VARCHAR(50) NOT NULL,
    status VARCHAR(20)DEFAULT 'OPEN' CHECK(status IN('OPEN','ASSIGNED','IN_PROGRESS','FULFILLED','CANCELLED')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ,
    FOREIGN KEY(shelter_id)REFERENCES shelters(shelter_id)
);

--يمثل معلومات مؤسسة التي توفر الاحتياجات 
CREATE TABLE organizations(
organization_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY    ,
name VARCHAR(150) NOT NULL UNIQUE ,
contact_email VARCHAR(255) NOT NULL UNIQUE, 
phone VARCHAR(30),
created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

--سيوفر ربط بين احتاج و مؤسسة يلي تؤيد توفيرى
CREATE TABLE assignments(
  assignment_id  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY ,
   need_id BIGINT NOT NULL,
   organization_id BIGINT NOT NULL ,
   --سيوفر انه احتاج مركز انه يمكن لاكثر من مؤسسة تقدم طلب لتوفيره و مركز سيقرر اي مؤسسة تلبي طلب
   status VARCHAR(20)DEFAULT 'ASSIGNED' CHECK(status IN('ASSIGNED','IN_PROGRESS','FULFILLED','CANCELLED')),--سيوفر انه  احتاج مركز انه يمكن لاكثر من مؤسسة تقدم طلب لتوفير و مركز سيقرر اي مؤسسة تلبي طلب
   assigned TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
   updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
   FOREIGN KEY(need_id)REFERENCES needs(need_id),
   FOREIGN KEY(organization_id)REFERENCES organizations(organization_id)
);
--لربط بين التزام مؤسسة و توقيرها لهدا اللالتزام
CREATE TABLE deliveries(
    delivery_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY ,
    assignment_id BIGINT  NOT NULL,
    quantity NUMERIC(12,2) NOT NULL CHECK(quantity>0),
    delivery_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
     FOREIGN KEY(assignment_id)REFERENCES assignments(assignment_id)
)

