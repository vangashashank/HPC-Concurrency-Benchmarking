#pragma once
#include "IConcurrentSet.hpp"
#include <cstdint>
#include <memory>
#include <shared_mutex>

class ConcurrentTreap final : public IConcurrentSet {
    struct Node {
        int key;
        std::uint64_t priority;
        std::unique_ptr<Node> left, right;
        Node(int k, std::uint64_t p) : key(k), priority(p) {}
    };
    std::unique_ptr<Node> root_;
    std::size_t count_ = 0;
    std::uint64_t state_;
    mutable std::shared_mutex mutex_;
    std::uint64_t next_priority();
    static void rotate_left(std::unique_ptr<Node>& n);
    static void rotate_right(std::unique_ptr<Node>& n);
    bool add(std::unique_ptr<Node>& n, int key);
    static bool erase(std::unique_ptr<Node>& n, int key);
    static bool check(const Node* n, long long low, long long high, std::uint64_t parent_priority, std::size_t& count);
public:
    explicit ConcurrentTreap(std::uint64_t seed = 1) : state_(seed) {}
    bool contains(int key) const override;
    bool insert(int key) override;
    bool remove(int key) override;
    std::size_t size() const override;
    bool validate() const override;
};
