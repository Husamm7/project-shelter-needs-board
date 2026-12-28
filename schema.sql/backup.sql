--
-- PostgreSQL database dump
--

\restrict ZJJDhpKXoRLSB1toVGFFjCamocjgXRx83mWjXml7XcwPBvCErQ6btYVf4D9VLf0

-- Dumped from database version 16.16
-- Dumped by pg_dump version 16.16

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: assignment_idempotency_keys; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.assignment_idempotency_keys (
    id bigint NOT NULL,
    user_id bigint NOT NULL,
    idempotency_key character varying(128) NOT NULL,
    request_hash character varying(64) NOT NULL,
    assignment_id bigint NOT NULL,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL
);


ALTER TABLE public.assignment_idempotency_keys OWNER TO postgres;

--
-- Name: assignment_idempotency_keys_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

ALTER TABLE public.assignment_idempotency_keys ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.assignment_idempotency_keys_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: assignment_outbox; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.assignment_outbox (
    event_id bigint NOT NULL,
    event_type character varying(80) NOT NULL,
    payload jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    published_at timestamp with time zone,
    attempts integer DEFAULT 0 NOT NULL,
    last_error text
);


ALTER TABLE public.assignment_outbox OWNER TO postgres;

--
-- Name: assignment_outbox_event_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

ALTER TABLE public.assignment_outbox ALTER COLUMN event_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.assignment_outbox_event_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: assignments; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.assignments (
    assignment_id bigint NOT NULL,
    need_id bigint NOT NULL,
    organization_id bigint NOT NULL,
    status character varying(20) DEFAULT 'PENDING'::character varying,
    assigned timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    updated_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT assignments_status_check CHECK (((status)::text = ANY ((ARRAY['PENDING'::character varying, 'ASSIGNED'::character varying, 'IN_PROGRESS'::character varying, 'FULFILLED'::character varying, 'CANCELLED'::character varying, 'REJECTED'::character varying])::text[])))
);


ALTER TABLE public.assignments OWNER TO postgres;

--
-- Name: assignments_assignment_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

ALTER TABLE public.assignments ALTER COLUMN assignment_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.assignments_assignment_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: deliveries; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.deliveries (
    delivery_id bigint NOT NULL,
    assignment_id bigint NOT NULL,
    quantity numeric(12,2) NOT NULL,
    delivery_date timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT deliveries_quantity_check CHECK ((quantity > (0)::numeric))
);


ALTER TABLE public.deliveries OWNER TO postgres;

--
-- Name: deliveries_delivery_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

ALTER TABLE public.deliveries ALTER COLUMN delivery_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.deliveries_delivery_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: idempotency_keys; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.idempotency_keys (
    id bigint NOT NULL,
    idempotency_key character varying(255) NOT NULL,
    user_id bigint NOT NULL,
    endpoint character varying(255) NOT NULL,
    request_hash character varying(64) NOT NULL,
    response_body jsonb,
    status_code integer,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);


ALTER TABLE public.idempotency_keys OWNER TO postgres;

--
-- Name: idempotency_keys_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

ALTER TABLE public.idempotency_keys ALTER COLUMN id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.idempotency_keys_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: inbox_messages; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.inbox_messages (
    message_id character varying(255) NOT NULL,
    event_type character varying(100) NOT NULL,
    processed_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);


ALTER TABLE public.inbox_messages OWNER TO postgres;

--
-- Name: needs; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.needs (
    need_id bigint NOT NULL,
    shelter_id bigint NOT NULL,
    description text NOT NULL,
    category character varying(100) NOT NULL,
    quantity numeric(12,2) NOT NULL,
    unit character varying(50) NOT NULL,
    status character varying(20) DEFAULT 'OPEN'::character varying,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT needs_quantity_check CHECK ((quantity > (0)::numeric)),
    CONSTRAINT needs_status_check CHECK (((status)::text = ANY ((ARRAY['OPEN'::character varying, 'ASSIGNED'::character varying, 'IN_PROGRESS'::character varying, 'FULFILLED'::character varying, 'CANCELLED'::character varying])::text[])))
);


ALTER TABLE public.needs OWNER TO postgres;

--
-- Name: needs_need_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

ALTER TABLE public.needs ALTER COLUMN need_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.needs_need_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: organizations; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.organizations (
    organization_id bigint NOT NULL,
    name character varying(150) NOT NULL,
    contact_email character varying(255) NOT NULL,
    phone character varying(30),
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP
);


ALTER TABLE public.organizations OWNER TO postgres;

--
-- Name: organizations_organization_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

ALTER TABLE public.organizations ALTER COLUMN organization_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.organizations_organization_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: shelters; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.shelters (
    shelter_id bigint NOT NULL,
    name character varying(200) NOT NULL,
    location character varying(250) NOT NULL,
    capacity integer NOT NULL,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT shelters_capacity_check CHECK ((capacity > 0))
);


ALTER TABLE public.shelters OWNER TO postgres;

--
-- Name: shelters_shelter_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

ALTER TABLE public.shelters ALTER COLUMN shelter_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.shelters_shelter_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: users; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.users (
    user_id bigint NOT NULL,
    username character varying(100) NOT NULL,
    email character varying(255) NOT NULL,
    password_hash character varying(255) NOT NULL,
    role character varying(20) NOT NULL,
    shelter_id bigint,
    organization_id bigint,
    is_active boolean DEFAULT true NOT NULL,
    created_at timestamp without time zone DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT users_role_check CHECK (((role)::text = ANY ((ARRAY['ADMIN'::character varying, 'SHELTER'::character varying, 'ORGANIZATION'::character varying])::text[])))
);


ALTER TABLE public.users OWNER TO postgres;

--
-- Name: users_user_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

ALTER TABLE public.users ALTER COLUMN user_id ADD GENERATED ALWAYS AS IDENTITY (
    SEQUENCE NAME public.users_user_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Data for Name: assignment_idempotency_keys; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.assignment_idempotency_keys (id, user_id, idempotency_key, request_hash, assignment_id, created_at) FROM stdin;
\.


--
-- Data for Name: assignment_outbox; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.assignment_outbox (event_id, event_type, payload, created_at, published_at, attempts, last_error) FROM stdin;
\.


--
-- Data for Name: assignments; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.assignments (assignment_id, need_id, organization_id, status, assigned, updated_at) FROM stdin;
\.


--
-- Data for Name: deliveries; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.deliveries (delivery_id, assignment_id, quantity, delivery_date) FROM stdin;
\.


--
-- Data for Name: idempotency_keys; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.idempotency_keys (id, idempotency_key, user_id, endpoint, request_hash, response_body, status_code, created_at) FROM stdin;
1	need-test-001	2	/shelters/1/needs	3b460b0a84ee22fbdea5380369e562de02020deea08fc8b01afc9f1c557d1b73	{"message": "Need created successfully", "need_id": 1}	201	2026-12-28 12:27:44.53657
2	need-test-002	2	/shelters/1/needs	dbe07283519444bfd0fd0f7a6d1c012f49c1773bb599d443f4a869e28ca33b22	{"message": "Need created successfully", "need_id": 2}	201	2026-12-28 12:31:44.681442
\.


--
-- Data for Name: inbox_messages; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.inbox_messages (message_id, event_type, processed_at) FROM stdin;
\.


--
-- Data for Name: needs; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.needs (need_id, shelter_id, description, category, quantity, unit, status, created_at) FROM stdin;
2	1	Needed water supplies	Water	10.50	kg	OPEN	2026-12-28 12:31:44.681442
1	1	Needed food supplies	Food	20.50	kg	OPEN	2026-12-28 12:27:44.53657
\.


--
-- Data for Name: organizations; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.organizations (organization_id, name, contact_email, phone, created_at) FROM stdin;
\.


--
-- Data for Name: shelters; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.shelters (shelter_id, name, location, capacity, created_at) FROM stdin;
1	Husam Shelter	Gaza City	100	2026-12-28 12:16:35.678154
\.


--
-- Data for Name: users; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.users (user_id, username, email, password_hash, role, shelter_id, organization_id, is_active, created_at) FROM stdin;
1	ahmad_user	ahmad@example.com	fb00fb4e0af984f3f995dc3b26e2a666b9877fa811c45aa73c7c546c5e726e54	ADMIN	\N	\N	t	2026-12-28 11:23:12.050844
2	husam_user	husam@example.com	9c71a7073f9b39b84b6c8854a78c29463559a2d4c3dff8b787f7832b09df67f0	SHELTER	1	\N	t	2026-12-28 12:01:51.032634
\.


--
-- Name: assignment_idempotency_keys_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.assignment_idempotency_keys_id_seq', 1, false);


--
-- Name: assignment_outbox_event_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.assignment_outbox_event_id_seq', 1, false);


--
-- Name: assignments_assignment_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.assignments_assignment_id_seq', 1, false);


--
-- Name: deliveries_delivery_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.deliveries_delivery_id_seq', 1, false);


--
-- Name: idempotency_keys_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.idempotency_keys_id_seq', 2, true);


--
-- Name: needs_need_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.needs_need_id_seq', 2, true);


--
-- Name: organizations_organization_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.organizations_organization_id_seq', 1, false);


--
-- Name: shelters_shelter_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.shelters_shelter_id_seq', 1, true);


--
-- Name: users_user_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.users_user_id_seq', 2, true);


--
-- Name: assignment_idempotency_keys assignment_idempotency_keys_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.assignment_idempotency_keys
    ADD CONSTRAINT assignment_idempotency_keys_pkey PRIMARY KEY (id);


--
-- Name: assignment_outbox assignment_outbox_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.assignment_outbox
    ADD CONSTRAINT assignment_outbox_pkey PRIMARY KEY (event_id);


--
-- Name: assignments assignments_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.assignments
    ADD CONSTRAINT assignments_pkey PRIMARY KEY (assignment_id);


--
-- Name: deliveries deliveries_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.deliveries
    ADD CONSTRAINT deliveries_pkey PRIMARY KEY (delivery_id);


--
-- Name: idempotency_keys idempotency_keys_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.idempotency_keys
    ADD CONSTRAINT idempotency_keys_pkey PRIMARY KEY (id);


--
-- Name: idempotency_keys idempotency_keys_user_id_endpoint_idempotency_key_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.idempotency_keys
    ADD CONSTRAINT idempotency_keys_user_id_endpoint_idempotency_key_key UNIQUE (user_id, endpoint, idempotency_key);


--
-- Name: inbox_messages inbox_messages_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.inbox_messages
    ADD CONSTRAINT inbox_messages_pkey PRIMARY KEY (message_id);


--
-- Name: needs needs_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.needs
    ADD CONSTRAINT needs_pkey PRIMARY KEY (need_id);


--
-- Name: organizations organizations_contact_email_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.organizations
    ADD CONSTRAINT organizations_contact_email_key UNIQUE (contact_email);


--
-- Name: organizations organizations_name_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.organizations
    ADD CONSTRAINT organizations_name_key UNIQUE (name);


--
-- Name: organizations organizations_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.organizations
    ADD CONSTRAINT organizations_pkey PRIMARY KEY (organization_id);


--
-- Name: shelters shelters_name_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.shelters
    ADD CONSTRAINT shelters_name_key UNIQUE (name);


--
-- Name: shelters shelters_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.shelters
    ADD CONSTRAINT shelters_pkey PRIMARY KEY (shelter_id);


--
-- Name: assignment_idempotency_keys uq_assignment_idempotency_user_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.assignment_idempotency_keys
    ADD CONSTRAINT uq_assignment_idempotency_user_key UNIQUE (user_id, idempotency_key);


--
-- Name: users users_email_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_email_key UNIQUE (email);


--
-- Name: users users_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (user_id);


--
-- Name: users users_username_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_username_key UNIQUE (username);


--
-- Name: ix_assignment_outbox_pending; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_assignment_outbox_pending ON public.assignment_outbox USING btree (event_id) WHERE (published_at IS NULL);


--
-- Name: uq_assignments_one_active_per_need; Type: INDEX; Schema: public; Owner: postgres
--

CREATE UNIQUE INDEX uq_assignments_one_active_per_need ON public.assignments USING btree (need_id) WHERE ((status)::text = ANY ((ARRAY['ASSIGNED'::character varying, 'IN_PROGRESS'::character varying])::text[]));


--
-- Name: assignment_idempotency_keys assignment_idempotency_keys_assignment_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.assignment_idempotency_keys
    ADD CONSTRAINT assignment_idempotency_keys_assignment_id_fkey FOREIGN KEY (assignment_id) REFERENCES public.assignments(assignment_id);


--
-- Name: assignments assignments_need_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.assignments
    ADD CONSTRAINT assignments_need_id_fkey FOREIGN KEY (need_id) REFERENCES public.needs(need_id);


--
-- Name: assignments assignments_organization_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.assignments
    ADD CONSTRAINT assignments_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(organization_id);


--
-- Name: deliveries deliveries_assignment_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.deliveries
    ADD CONSTRAINT deliveries_assignment_id_fkey FOREIGN KEY (assignment_id) REFERENCES public.assignments(assignment_id);


--
-- Name: needs needs_shelter_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.needs
    ADD CONSTRAINT needs_shelter_id_fkey FOREIGN KEY (shelter_id) REFERENCES public.shelters(shelter_id);


--
-- Name: users users_organization_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_organization_id_fkey FOREIGN KEY (organization_id) REFERENCES public.organizations(organization_id);


--
-- Name: users users_shelter_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_shelter_id_fkey FOREIGN KEY (shelter_id) REFERENCES public.shelters(shelter_id);


--
-- PostgreSQL database dump complete
--

\unrestrict ZJJDhpKXoRLSB1toVGFFjCamocjgXRx83mWjXml7XcwPBvCErQ6btYVf4D9VLf0

